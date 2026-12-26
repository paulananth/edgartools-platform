---
name: data-storytelling
description: Turns findings from data into a story that moves a named audience to a decision - problem, evidence, turning point, next step - with honest, uncluttered charts and a storyboard. Use when asked to tell a data story, present findings, build a narrative or deck from figures, choose or clean up a chart, or storyboard results.
---

# Data storytelling

A data story joins three things: the **data**, a **narrative** and **visuals**. Data with a narrative explains; a narrative
with visuals engages; visuals with data enlighten. The three together change what someone does, and that change is the aim.

Work the steps in order. Each ends when its check holds.

## 1. Name the audience and the decision

Ask who decides, what problem they are trying to solve, what they already know and what they want to know. Judge how
technical they are: for people outside the subject, use everyday words and more pictures than numbers. A story for people who
run the work (operational: what to do this week, told with its detail) differs from one for people accountable for direction
(strategic: what to commit to, told with its consequence).

**Check:** one sentence names the reader and the decision. Ask the user if it cannot be written. Claude asks for the reader and the decision through the built-in AskUserQuestion tool.

## 2. State one problem

Write the problem, how it will be examined and how far it reaches (which period, which population), in one or two sentences.
One story holds one problem. A second problem is a second story.

**Check:** the reader could repeat the problem after one reading.

## 3. Get the figures

Every figure comes from a source that can be named. On this platform, ask for it by
[asking the data a question](../auto-ontology-product-query/SKILL.md), read the query behind the answer, and keep what the
data lacks beside the figure. An **insight** is a pattern found in the data that the reader did not already see and can act on.

- **The reader's words set the population.** Say which things a phrase such as "the market" counts here, and leave out what
  a reader would not expect inside it: it can reverse the headline.
- **Reuse figures already checked** (answers graded right) before asking again; ask nothing while a graded run is going.
- **Name what may drive a figure:** one contributor holding a large share of the rows can make a finding about it look like
  a finding about everyone. Say so until it is measured without it.

**Check:** each figure has a source, a period and a unit, and its gaps are written down.

## 4. Shape the story

| Part | What it does |
|---|---|
| Opening | Why are we here: the problem, the people or things it touches, why it matters to this reader. Dramatic or quiet, as the occasion asks |
| Build-up | The findings in an order that raises the question the turning point answers. Say how they were reached |
| Turning point | The one insight the story exists for |
| Aftermath | What follows from it, leading to the ending |
| Ending | A way to solve the problem and one next step the reader can take now, small enough to say yes to |

Lengthen or shorten a part to fit the form; a message of three lines still has an opening, a point and a next step.

- **Say which reasoning you are using.** Going from observations to a general claim gives a likely theory: word it "probably"
  or "suggests". Testing a claim already held gives support or refutation. Two things moving together is not one causing the other.
- Choose a few memorable words for the point and repeat them. Keep the tone calm: the reader is on your side.
- Expect "no". Change is hard, so offer the smaller step or a second way.

**Check:** removing any finding would weaken the turning point. A finding that would not is cut.

## 5. Choose each chart

| The reader must see | Use |
|---|---|
| Sizes across categories | Bar |
| Change over time | Line |
| Parts of a total over time | Stacked area |
| How two measures move together | Scatter |
| A few exact values | A small table, rarely on a slide |

A pie makes close values hard to compare: use a bar. A single number needs no chart. For colours, marks and accessibility,
follow the `dataviz` skill where the agent has it.

## 6. Make each chart honest

- A bar's value axis starts at zero. Where an axis must be cut, say so on the chart.
- Equal distances on an axis are equal amounts, time intervals included.
- Name the source on or beside the chart.
- Say what the data does not cover where the reader reads the figure, never only in a footnote.
- Show no value the reader may not see (a personal value, a licensed identifier).

**Check:** a reader who saw only this chart would draw no conclusion the data does not bear.

## 7. Remove clutter and direct the eye

- One chart, one point. Split a crowded chart into two.
- Delete whatever carries no information: decoration, repeated labels, heavy grid lines. Interesting is not the same as useful.
- Show what matters first by size, position and colour, in the order the reader reads (left to right, top to bottom, in English).
- Colour marks the point and nothing else; several colours only to tell several trends apart. Blue with orange stays readable
  for a colour-blind reader.
- A dense chart suits a reader who will study it, never a slide seen for seconds.

**Check:** shown for five seconds, the point is the first thing seen.

## 8. Say it briefly and clearly

A few main points, three or four sentences for each, clear examples, technical detail in footnotes or an appendix. Nobody
is moved by what they did not understand. Prepare the questions the reader will ask and invite them at the end.

## 9. Storyboard, then read it aloud

Write the theme as one sentence that states the message ("Hiring has to change"), never a topic ("Hiring"). Lay the visuals
out as beginning, middle and end, and try another order. Then say aloud what each one shows: a panel that is hard to say, that
teaches nothing new or that leaves the wrong impression is redrawn.

**Done when** the panels, read in order, give one problem, one message and one next step, and a panel that adds none of these
is gone.

## Output

Unless asked for a finished deck or page, give the storyboard: the theme, then one line per panel with its part of the story,
its headline stated as a finding, its chart type and its source; then the next step and the gaps.
