# DRAFT: the rule for counting unused foreshock cases for the waveform index

**A draft with open fields. Not a registration, not accepted, nothing counted.** Written 2027-01-01 from the paper's main text only ([comparison of two blind readings](../_waveform-null/reading/comparison.md)); the supplement has not been read. It is step B of [PROGRAMME_REVIEW](../../docs/PROGRAMME_REVIEW.md) § 4, experiment 2. **Disclosure, 2027-01-01:** the session that wrote this draft had seen, in one reader's report, a few fragments about the settings of a later paper's preprint (doi 10.1016/j.eqrea.2026.100457). No field here uses them; the owner may want someone else to fill the open fields on the constant, the band and the exponent.
The count reads a list of real earthquakes, so it needs the owner's yes, and it needs this rule frozen in a commit first: the count shows which earthquakes were followed by a larger one.

Fields marked **OPEN** must be closed before that commit. Whoever closes one that depends on the supplement must not have seen index values.

## 1. What is counted

How many earthquakes exist that (a) the paper's own definition calls foreshocks, (b) its authors did not use, (c) this project has not reserved, and (d) could be scored without knowing the outcome. No waveform is opened and no index is computed.

## 2. The list

- One catalogue, retrieved once, with its retrieval time and checksum recorded. **OPEN:** which. The paper used the USGS catalogue; proposed: ComCat, preferred magnitude, as it stands on the day.
- Earthquakes of magnitude 6.0 or more, from 2011-01-01 to 11 days before the retrieval.
- **OPEN:** a depth limit. The paper gives none and calls depth unexplored. Proposed: none, with depth reported.

## 3. A sequence, and one case from each

The paper counts more than one earthquake of a sequence as separate foreshocks. Here a sequence gives one case.

- Two listed earthquakes are **linked** if they are within 10 days and 50 km (epicentres) of each other. A **sequence** is a set connected by links.
- The **candidate** of a sequence is its first earthquake of magnitude 6.0 or more. Later members are neither cases nor comparisons.
- **OPEN:** whether 50 km is enough for the largest ruptures. Proposed: keep 50 km, because it is the paper's, and report how many sequences would merge at 100 km.

## 4. Case, comparison, set aside

For each candidate, from the list alone:

| Class | Rule |
|---|---|
| **Set aside: early follower** | a larger earthquake within 50 km inside the first 45 minutes. The paper is silent on these; an index over that window would contain the answer. Counted and reported, never scored |
| **Foreshock case** | not set aside, and a larger earthquake within 10 days and 50 km |
| **Comparison** | not set aside, and none |

- "Larger" is by the catalogue's magnitude, strictly. The paper prints both "larger" and "equal or greater"; the number under the second reading is reported beside the first.
- **OPEN:** a candidate that itself follows a larger earthquake within 10 days and 50 km cannot arise under § 3 (it would not be first in its sequence). One that follows a larger one farther away or earlier can. Proposed: keep it, and record the time since the last earthquake of magnitude 6 or more within 300 km, for the test's matching.

## 5. Left out before counting

1. **The authors' own earthquakes.** **OPEN until the supplement has been read** (decision 19): the reader passes on only which earthquakes to leave out, as times and places, and no index value. A sequence with any earthquake of theirs is left out whole.
   If the supplement stays unread there is no safe rule: the main text does not say which earthquakes outside its three regions were used.
2. **Reserved here**: California from 2007-01-01, and Nepal and Türkiye in all years, by the project's region polygons. A sequence with any member inside is left out whole.
3. **Too recent**: a candidate less than 11 days before the retrieval.

## 6. Usable, decided without the outcome

A case counts toward the marks only if it could be scored. That is decided by a rule that sees the candidate's time, place and magnitude and nothing after its 45 minutes:

- a station with a continuous vertical velocity channel listed in a public inventory for that day, within a distance limit. **OPEN:** the limit and the data centres. The paper names IRIS and, for Japan, Hi-net, which needs an account; the earlier papers use the closest station, 30 to 90 km away.
- The rule is applied by a program to every candidate alike, cases and comparisons, before anybody looks at which is which. No record is opened at this stage; whether the record is clean is the test's business and is judged there on a window cut at 45 minutes.

## 7. What is published

Counts only: candidates, sequences, set aside, foreshock cases, comparisons, usable of each, by year, and the number left out under each rule of § 5. The list itself is stored outside git with its checksum.

## 8. Marks, from the review

| Usable foreshock cases | Then |
|---|---|
| 8 or more | offer the [locked test](waveform-index-locked-test.md) to the owner |
| 3 to 7 | publish the count and the year in which 8 is likely |
| fewer than 3 | close the line until new earthquakes come |

What 8 cases can and cannot show against ordinary clustering is in [WAVEFORM_INDEX](../../docs/WAVEFORM_INDEX.md) § 5. A low count says nothing about whether the index works.

## 9. Open fields, in one place

| Field | Proposed | Who can close it |
|---|---|---|
| Catalogue and magnitude type | ComCat, preferred magnitude | the owner |
| Depth limit | none | a seismologist |
| Link distance | 50 km | a seismologist |
| The authors' earthquakes | from the supplement | the owner (decision 19), then a reader who chooses no rules |
| Station rule and distance limit | closest listed station within 100 km | a seismologist; depends on the supplement's station rule |
| Whether Hi-net may be used | no account is opened without the owner's yes | the owner |
