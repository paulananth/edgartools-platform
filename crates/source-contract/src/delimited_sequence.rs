//! Bounded delimited text, CSV or TSV, read as a stream: a header line, then one
//! record per line, each handed on as a JSON object of header to text, so the
//! ordinary configured projection reads it. Whole files are read the same way by
//! `formats::csv` and `formats::tsv`; a large one is read here, one record at a
//! time. Callbacks prepare candidates. Only a successful EOF permits publication.
use std::cell::Cell;
use std::io::{self, Read};

use serde_json::{Map, Value};

use crate::{json_sequence::Stats, Rejected};

#[derive(Clone, Copy)]
pub struct Limits {
    pub max_bytes: usize,
    /// One record's bytes as written: quotes, separators and its line end.
    pub max_record: usize,
    pub max_records: usize,
}

#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Format {
    /// Commas, with CSV quoting.
    Csv,
    /// Tabs, with no quoting: a tab never occurs inside a value.
    Tsv,
}

impl Format {
    pub fn named(name: &str) -> Result<Self, Rejected> {
        match name {
            "csv" => Ok(Self::Csv),
            "tsv" => Ok(Self::Tsv),
            other => Err(Rejected::new("contract", format!("a delimited stream is csv or tsv, not {other}"))),
        }
    }
}

struct Budget<'a, R> {
    source: R,
    total: &'a Cell<usize>,
    exceeded: &'a Cell<bool>,
    max_bytes: usize,
    /// Where the record being read starts, and whether it ran over its bound with no end.
    start: &'a Cell<u64>,
    unended: &'a Cell<bool>,
    max_record: usize,
}

impl<R: Read> Read for Budget<'_, R> {
    fn read(&mut self, target: &mut [u8]) -> io::Result<usize> {
        // The reader asks for more only once it has taken what it holds: all of it belongs to the record being read.
        if (self.total.get() as u64).saturating_sub(self.start.get()) > self.max_record as u64 {
            self.unended.set(true);
            return Err(io::Error::new(io::ErrorKind::InvalidData, "delimited record over its bound"));
        }
        let n = self.source.read(target)?;
        match self.total.get().checked_add(n) {
            Some(total) if total <= self.max_bytes => {
                self.total.set(total);
                Ok(n)
            }
            _ => {
                self.exceeded.set(true);
                Err(io::Error::new(io::ErrorKind::InvalidData, "delimited byte budget exceeded"))
            }
        }
    }
}

fn text(bytes: &[u8], encoding: &str) -> Result<String, Rejected> {
    let decoded = crate::formats::decode_one(bytes, encoding)?;
    String::from_utf8(decoded.into_owned()).map_err(|error| Rejected::new("malformed", error))
}

/// Reads every record, handing each to `consume` with its zero-based ordinal.
/// `encoding` is one declared encoding: deciding between two needs the whole file.
pub fn scan<R: Read, F: FnMut(Value, usize) -> Result<(), Rejected>>(
    source: R, format: Format, encoding: &str, limits: Limits, mut consume: F,
) -> Result<Stats, Rejected> {
    if limits.max_bytes == 0 || limits.max_record == 0 || !crate::formats::ENCODINGS.contains(&encoding) {
        return Err(Rejected::new("contract", "invalid delimited stream encoding or limits"));
    }
    let total = Cell::new(0);
    let exceeded = Cell::new(false);
    let start = Cell::new(0);
    let unended = Cell::new(false);
    let budget = Budget { source, total: &total, exceeded: &exceeded, max_bytes: limits.max_bytes,
                          start: &start, unended: &unended, max_record: limits.max_record };
    let mut reader = ::csv::ReaderBuilder::new()
        .has_headers(true)
        .delimiter(if format == Format::Tsv { b'\t' } else { b',' })
        .quoting(format == Format::Csv)
        .from_reader(budget);
    let failed = |error: ::csv::Error| {
        if unended.get() {
            let which = if start.get() == 0 { "the header" } else { "a record" };
            Rejected::new("limit_exceeded", format!("{which} is over {} bytes", limits.max_record))
        } else if exceeded.get() {
            Rejected::new("limit_exceeded", format!("more than {} bytes", limits.max_bytes))
        } else {
            Rejected::new("malformed", error)
        }
    };
    let headers = reader.byte_headers().map_err(failed)?.clone();
    let mut end = reader.position().byte();
    if end > limits.max_record as u64 {
        return Err(Rejected::new("limit_exceeded", format!("the header is over {} bytes", limits.max_record)));
    }
    let names = headers.iter().map(|name| text(name, encoding)).collect::<Result<Vec<_>, _>>()?;
    if names.iter().enumerate().any(|(i, name)| names[..i].contains(name)) {
        // Reading whole keeps both columns; one record object cannot.
        return Err(Rejected::new("malformed", "a header name occurs twice"));
    }
    start.set(end);
    let mut record = ::csv::ByteRecord::new();
    let mut count = 0usize;
    while reader.read_byte_record(&mut record).map_err(failed)? {
        if count == limits.max_records {
            return Err(Rejected::new("limit_exceeded", format!("more than {} records", limits.max_records)));
        }
        let begun = std::mem::replace(&mut end, reader.position().byte());
        start.set(end);
        if end - begun > limits.max_record as u64 {
            return Err(Rejected::new("limit_exceeded", format!("record {} is over {} bytes", count + 1, limits.max_record)));
        }
        let mut object = Map::with_capacity(names.len());
        for (name, cell) in names.iter().zip(record.iter()) {
            object.insert(name.clone(), Value::String(text(cell, encoding)?));
        }
        consume(Value::Object(object), count)?;
        count += 1;
    }
    Ok(Stats { records: count, bytes: total.get() })
}
