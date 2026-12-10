//! The values a derived build computes with: exact decimals (a logarithm or an exponential to 60 significant
//! digits), 64-bit whole numbers, text, truth values and dates, with
//! SQL's empty value. A number is never binary floating point.

use std::cmp::Ordering;
use std::fmt::Write as _;
use std::str::FromStr;

use chrono::{DateTime, FixedOffset, NaiveDate, NaiveDateTime};
use dashu_int::IBig;
use serde_json::Value as J;

/// The places a division, a logarithm or an exponential keeps (PostgreSQL numeric keeps at least 16 significant
/// digits; a column's declared scale is far below this, so the stored value is the same).
pub const QUOTIENT_PLACES: i64 = 40;
/// The significant digits `ln` and `exp` are computed to before they are rounded to `QUOTIENT_PLACES`.
const TRANSCENDENTAL_DIGITS: usize = 60;

/// An exact decimal: `units / 10^places`.
#[derive(Clone, Debug)]
pub struct Dec {
    pub units: IBig,
    pub places: i64,
}

#[derive(Clone, Debug)]
pub enum V {
    Null,
    Bool(bool),
    Int(i64),
    Dec(Dec),
    Text(String),
    Date(NaiveDate),
    Timestamp(NaiveDateTime),
    Instant(DateTime<FixedOffset>),
    /// A read's cell of a type a build does not compute with (JSON, bytes, a time of day): carried as sent, never
    /// compared or computed.
    Opaque(J),
}

/// A logical silver type, as the build's values, reads and casts name it.
#[derive(Clone, Debug, PartialEq)]
pub enum T {
    Bool,
    Int,
    Dec(Option<(i64, i64)>),
    Text,
    Date,
    Timestamp,
    Instant,
    Opaque,
}

fn ten(power: i64) -> IBig {
    IBig::from(10u8).pow(usize::try_from(power).expect("a power of ten is not negative"))
}

fn sign(value: &IBig) -> i8 {
    match value.cmp(&IBig::ZERO) {
        Ordering::Less => -1,
        Ordering::Equal => 0,
        Ordering::Greater => 1,
    }
}

fn magnitude(value: &IBig) -> IBig {
    if sign(value) < 0 { -value.clone() } else { value.clone() }
}

/// `numerator / denominator`, rounded half away from zero.
fn rounded_quotient(numerator: IBig, denominator: IBig) -> IBig {
    let quotient = &numerator / &denominator;
    let remainder = &numerator % &denominator;
    if magnitude(&remainder) * IBig::from(2u8) >= magnitude(&denominator) {
        quotient + IBig::from(sign(&numerator) * sign(&denominator))
    } else {
        quotient
    }
}

impl Dec {
    pub fn from_int(value: i64) -> Self {
        Dec { units: IBig::from(value), places: 0 }
    }

    pub fn parse(text: &str) -> Result<Self, String> {
        let wrong = || format!("{text:?} is no exact decimal");
        let trimmed = text.trim();
        let (negative, body) = match trimmed.strip_prefix('-') {
            Some(rest) => (true, rest),
            None => (false, trimmed.strip_prefix('+').unwrap_or(trimmed)),
        };
        let (mantissa, exponent) = match body.find(['e', 'E']) {
            Some(at) => (&body[..at], body[at + 1..].parse::<i64>().map_err(|_| wrong())?),
            None => (body, 0),
        };
        let (whole, fraction) = mantissa.split_once('.').unwrap_or((mantissa, ""));
        if whole.is_empty() && fraction.is_empty()
            || !whole.chars().chain(fraction.chars()).all(|c| c.is_ascii_digit())
        {
            return Err(wrong());
        }
        let digits = format!("{whole}{fraction}");
        let mut units = IBig::from_str(if digits.is_empty() { "0" } else { &digits }).map_err(|_| wrong())?;
        let mut places = fraction.len() as i64 - exponent;
        if places < 0 {
            units *= ten(-places);
            places = 0;
        }
        if places > 1000 {
            return Err(wrong());
        }
        Ok(Dec { units: if negative { -units } else { units }, places })
    }

    fn at(&self, places: i64) -> IBig {
        &self.units * ten(places - self.places)
    }

    pub fn add(&self, other: &Dec) -> Dec {
        let places = self.places.max(other.places);
        Dec { units: self.at(places) + other.at(places), places }
    }

    pub fn sub(&self, other: &Dec) -> Dec {
        let places = self.places.max(other.places);
        Dec { units: self.at(places) - other.at(places), places }
    }

    pub fn mul(&self, other: &Dec) -> Dec {
        Dec { units: &self.units * &other.units, places: self.places + other.places }
    }

    pub fn div(&self, other: &Dec) -> Result<Dec, String> {
        if sign(&other.units) == 0 {
            return Err("division by zero".into());
        }
        let places = QUOTIENT_PLACES.max(self.places).max(other.places);
        // (a / 10^sa) / (b / 10^sb) * 10^places = a * 10^(sb + places) / (b * 10^sa)
        let numerator = &self.units * ten(other.places + places);
        let denominator = &other.units * ten(self.places);
        Ok(Dec { units: rounded_quotient(numerator, denominator), places })
    }

    /// Rounded half away from zero to `places` (a negative count rounds to tens, hundreds and so on); more places than
    /// the value holds pad it with zeros.
    pub fn round(&self, places: i64) -> Dec {
        if places >= self.places {
            return Dec { units: self.at(places), places };
        }
        let target = places.max(0);
        let mut units = rounded_quotient(self.units.clone(), ten(self.places - places));
        if places < 0 {
            units *= ten(-places);
        }
        Dec { units, places: target }
    }

    pub fn abs(&self) -> Dec {
        Dec { units: magnitude(&self.units), places: self.places }
    }

    pub fn neg(&self) -> Dec {
        Dec { units: -self.units.clone(), places: self.places }
    }

    pub fn is_zero(&self) -> bool {
        sign(&self.units) == 0
    }

    pub fn cmp(&self, other: &Dec) -> Ordering {
        let places = self.places.max(other.places);
        self.at(places).cmp(&other.at(places))
    }

    /// The whole number, when it is one that fits 64 bits.
    pub fn whole(&self) -> Option<i64> {
        let units = self.round(0).units;
        i64::try_from(units).ok()
    }

    /// The value with no trailing zeros after the point: the form two equal numbers share.
    pub fn normal(&self) -> Dec {
        let mut out = self.clone();
        while out.places > 0 && sign(&(&out.units % IBig::from(10u8))) == 0 {
            out.units = &out.units / IBig::from(10u8);
            out.places -= 1;
        }
        out
    }

    pub fn ln(&self) -> Result<Dec, String> {
        if sign(&self.units) <= 0 {
            return Err("the logarithm of a number that is not above zero".into());
        }
        Ok(Self::from_big(self.to_big().ln()))
    }

    pub fn exp(&self) -> Dec {
        Self::from_big(self.to_big().exp())
    }

    /// The value as a decimal of `TRANSCENDENTAL_DIGITS` significant digits, for `ln` and `exp`.
    fn to_big(&self) -> dashu_float::DBig {
        dashu_float::DBig::from_parts(self.units.clone(), -(self.places as isize))
            .with_precision(TRANSCENDENTAL_DIGITS)
            .value()
    }

    fn from_big(value: dashu_float::DBig) -> Dec {
        let repr = value.into_repr();
        let (units, exponent) = (repr.significand().clone(), repr.exponent());
        let exact = if exponent >= 0 {
            Dec { units: units * ten(exponent as i64), places: 0 }
        } else {
            Dec { units, places: -(exponent as i64) }
        };
        exact.round(QUOTIENT_PLACES)
    }
}

impl std::fmt::Display for Dec {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        let digits = magnitude(&self.units).to_string();
        let places = self.places as usize;
        let padded = if digits.len() <= places { format!("{}{digits}", "0".repeat(places + 1 - digits.len())) } else { digits };
        let (whole, fraction) = padded.split_at(padded.len() - places);
        if sign(&self.units) < 0 {
            f.write_char('-')?;
        }
        f.write_str(whole)?;
        if places > 0 {
            f.write_char('.')?;
            f.write_str(fraction)?;
        }
        Ok(())
    }
}

impl T {
    /// The logical type a spec names; a binary floating type is refused: a build's numbers are exact.
    pub fn parse(logical: &str) -> Result<T, String> {
        let compact: String = logical.chars().filter(|c| !c.is_whitespace()).collect();
        Ok(match compact.as_str() {
            "BOOLEAN" => T::Bool,
            "TINYINT" | "SMALLINT" | "INTEGER" | "BIGINT" | "UTINYINT" | "USMALLINT" | "UINTEGER" => T::Int,
            "UBIGINT" | "HUGEINT" | "UHUGEINT" => T::Dec(None),
            "VARCHAR" | "UUID" => T::Text,
            "DATE" => T::Date,
            "TIMESTAMP" => T::Timestamp,
            "TIMESTAMPWITHTIMEZONE" => T::Instant,
            _ => {
                let inner = compact.strip_prefix("DECIMAL(").and_then(|rest| rest.strip_suffix(')'));
                let parts = inner.and_then(|inner| inner.split_once(','));
                match parts.and_then(|(p, s)| Some((p.parse::<i64>().ok()?, s.parse::<i64>().ok()?))) {
                    Some((precision, scale)) if 0 <= scale && scale <= precision => T::Dec(Some((precision, scale))),
                    _ => return Err(format!("No derived type for {logical:?}: a build computes with BOOLEAN, whole numbers, DECIMAL(p,s), VARCHAR, DATE and TIMESTAMP")),
                }
            }
        })
    }
}

impl T {
    /// A read's or lookup's column type: what a build does not compute with is carried as it is sent.
    pub fn parse_read(logical: &str) -> T {
        T::parse(logical).unwrap_or(T::Opaque)
    }
}

impl V {
    /// A cell as the caller sends it, read as `kind`: a decimal is text or a whole number, never a binary float.
    pub fn from_json(cell: &J, kind: &T) -> Result<V, String> {
        if cell.is_null() {
            return Ok(V::Null);
        }
        let expected = match kind {
            T::Bool => "true or false",
            T::Int => "a whole number",
            T::Dec(_) => "an exact decimal, a whole number or text such as \"0.02\" (a binary float is refused)",
            T::Text => "text",
            T::Date => "a date, YYYY-MM-DD",
            T::Timestamp => "a timestamp, YYYY-MM-DD HH:MM:SS",
            T::Instant => "an RFC 3339 instant",
            T::Opaque => "a value",
        };
        let wrong = || format!("{cell} is not {expected}");
        Ok(match kind {
            T::Bool => V::Bool(cell.as_bool().ok_or_else(wrong)?),
            T::Int => match cell {
                J::Number(n) => V::Int(n.as_i64().ok_or_else(wrong)?),
                J::String(text) => V::Int(text.trim().parse().map_err(|_| wrong())?),
                _ => return Err(wrong()),
            },
            T::Dec(_) => match cell {
                J::Number(n) => V::Dec(Dec::from_int(n.as_i64().ok_or_else(wrong)?)),
                J::String(text) => V::Dec(Dec::parse(text)?),
                _ => return Err(wrong()),
            },
            T::Text => V::Text(cell.as_str().ok_or_else(wrong)?.to_string()),
            T::Date => V::Date(parse_date(cell.as_str().ok_or_else(wrong)?).ok_or_else(wrong)?),
            T::Timestamp => V::Timestamp(parse_timestamp(cell.as_str().ok_or_else(wrong)?).ok_or_else(wrong)?),
            T::Instant => V::Instant(DateTime::parse_from_rfc3339(cell.as_str().ok_or_else(wrong)?.trim()).map_err(|_| wrong())?),
            T::Opaque => V::Opaque(cell.clone()),
        })
    }

    pub fn to_json(&self) -> J {
        match self {
            V::Null => J::Null,
            V::Bool(b) => J::Bool(*b),
            V::Int(i) => J::from(*i),
            V::Dec(d) => J::String(d.to_string()),
            V::Text(t) => J::String(t.clone()),
            V::Date(d) => J::String(d.format("%Y-%m-%d").to_string()),
            V::Timestamp(t) => J::String(t.format("%Y-%m-%dT%H:%M:%S%.f").to_string()),
            V::Instant(t) => J::String(t.to_rfc3339()),
            V::Opaque(cell) => cell.clone(),
        }
    }

    pub fn is_null(&self) -> bool {
        matches!(self, V::Null)
    }

    pub fn as_dec(&self) -> Option<Dec> {
        match self {
            V::Int(i) => Some(Dec::from_int(*i)),
            V::Dec(d) => Some(d.clone()),
            _ => None,
        }
    }

    fn kind(&self) -> &'static str {
        match self {
            V::Null => "empty",
            V::Bool(_) => "a truth value",
            V::Int(_) | V::Dec(_) => "a number",
            V::Text(_) => "text",
            V::Date(_) => "a date",
            V::Timestamp(_) => "a timestamp",
            V::Instant(_) => "an instant",
            V::Opaque(_) => "a value a build carries but does not compute with",
        }
    }

    /// SQL comparison of two values that are not empty; values of two kinds are refused.
    pub fn compare(&self, other: &V) -> Result<Ordering, String> {
        Ok(match (self, other) {
            (V::Int(a), V::Int(b)) => a.cmp(b),
            (V::Bool(a), V::Bool(b)) => a.cmp(b),
            (V::Text(a), V::Text(b)) => a.cmp(b),
            (V::Date(a), V::Date(b)) => a.cmp(b),
            (V::Timestamp(a), V::Timestamp(b)) => a.cmp(b),
            (V::Date(a), V::Timestamp(b)) => a.and_hms_opt(0, 0, 0).unwrap().cmp(b),
            (V::Timestamp(a), V::Date(b)) => a.cmp(&b.and_hms_opt(0, 0, 0).unwrap()),
            (V::Instant(a), V::Instant(b)) => a.cmp(b),
            (a, b) => match (a.as_dec(), b.as_dec()) {
                (Some(x), Some(y)) => x.cmp(&y),
                _ => return Err(format!("{} and {} cannot be compared", a.kind(), b.kind())),
            },
        })
    }

    /// The text two equal values share, for grouping, distinct and hashing: empty values group together, and 1 and
    /// 1.0 are one number.
    pub fn key(&self, out: &mut String) {
        match self {
            V::Null => out.push('z'),
            V::Bool(b) => out.push_str(if *b { "b1" } else { "b0" }),
            V::Int(i) => { let _ = write!(out, "n{i}"); }
            V::Dec(d) => { let _ = write!(out, "n{}", d.normal()); }
            V::Text(t) => { out.push('t'); out.push_str(t); }
            V::Date(d) => { let _ = write!(out, "s{}", d.and_hms_opt(0, 0, 0).unwrap()); } // a date is its midnight
            V::Timestamp(t) => { let _ = write!(out, "s{t}"); }
            V::Instant(t) => { let _ = write!(out, "i{}", t.naive_utc()); }
            V::Opaque(cell) => { let _ = write!(out, "o{cell}"); }
        }
        out.push('\u{0}');
    }

    /// The value cast to `kind`, as SQL casts it (a decimal to a whole number or to fewer places rounds half away from
    /// zero).
    pub fn cast(&self, kind: &T) -> Result<V, String> {
        let wrong = || format!("{} cannot be cast to {kind:?}", self.kind());
        Ok(match (self, kind) {
            (V::Null, _) => V::Null,
            (V::Text(t), T::Text) => V::Text(t.clone()),
            (V::Timestamp(t), T::Text) => V::Text(t.format("%Y-%m-%d %H:%M:%S%.f").to_string()),
            (other, T::Text) => match other.to_json() {
                J::String(s) => V::Text(s),
                value => V::Text(value.to_string()),
            },
            (V::Bool(b), T::Bool) => V::Bool(*b),
            (V::Text(t), T::Bool) => match t.trim().to_ascii_lowercase().as_str() {
                "true" | "t" | "1" | "yes" => V::Bool(true),
                "false" | "f" | "0" | "no" => V::Bool(false),
                _ => return Err(wrong()),
            },
            (V::Int(i), T::Int) => V::Int(*i),
            (V::Dec(d), T::Int) => V::Int(d.whole().ok_or_else(|| "a number overflows a 64-bit whole number".to_string())?),
            (V::Text(t), T::Int) => V::Int(t.trim().parse().map_err(|_| wrong())?),
            (V::Int(_) | V::Dec(_) | V::Text(_), T::Dec(size)) => {
                let value = match self {
                    V::Text(t) => Dec::parse(t)?,
                    other => other.as_dec().unwrap(),
                };
                V::Dec(match size {
                    Some((precision, scale)) => {
                        let rounded = value.round(*scale);
                        if magnitude(&rounded.units) >= ten(*precision) {
                            return Err(format!("{value} overflows DECIMAL({precision},{scale})"));
                        }
                        rounded
                    }
                    None => value,
                })
            }
            (V::Date(d), T::Date) => V::Date(*d),
            (V::Timestamp(t), T::Date) => V::Date(t.date()),
            (V::Text(t), T::Date) => V::Date(parse_date(t).ok_or_else(wrong)?),
            (V::Timestamp(t), T::Timestamp) => V::Timestamp(*t),
            (V::Date(d), T::Timestamp) => V::Timestamp(d.and_hms_opt(0, 0, 0).unwrap()),
            (V::Text(t), T::Timestamp) => V::Timestamp(parse_timestamp(t).ok_or_else(wrong)?),
            (V::Instant(t), T::Instant) => V::Instant(*t),
            (V::Text(t), T::Instant) => V::Instant(DateTime::parse_from_rfc3339(t.trim()).map_err(|_| wrong())?),
            (V::Opaque(cell), T::Opaque) => V::Opaque(cell.clone()),
            _ => return Err(wrong()),
        })
    }
}

/// A calendar date, written `2024-01-31` or `20240131`.
pub fn parse_date(text: &str) -> Option<NaiveDate> {
    let text = text.trim();
    NaiveDate::parse_from_str(text, "%Y-%m-%d").or_else(|_| NaiveDate::parse_from_str(text, "%Y%m%d")).ok()
}

fn parse_timestamp(text: &str) -> Option<NaiveDateTime> {
    let text = text.trim();
    ["%Y-%m-%dT%H:%M:%S%.f", "%Y-%m-%d %H:%M:%S%.f"].iter()
        .find_map(|f| NaiveDateTime::parse_from_str(text, f).ok())
        .or_else(|| parse_date(text).map(|d| d.and_hms_opt(0, 0, 0).unwrap()))
}
