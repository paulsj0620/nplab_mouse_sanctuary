# Data browsing and individual weight trends

Data defaults to By mouse: Experiment → Diet → Mouse. Category counts include explicit missing observations; globally excluded and unmeasured mice remain visible. By data type offers category, organ, panel, metric and timepoint filters. All records retains the original paginated measurement/roster tables, versioned editing and full-data exports.

## Body weight in a mouse record

- The trend comes before a collapsed measurement table and filters. It uses all matching rows, independent of the table's 50-row pagination.
- Each mouse / metric ID / replicate / time representation gets a separate series. Valid ISO dates use proportional calendar-day spacing; numeric/weekly labels use the existing application's week interpretation. Endpoint or unrecognized timepoints remain in the table and are counted explicitly outside the chart.
- Raw observations are connected without smoothing, averaging, normalization or uncertainty estimates. Explicit missing observations break the line and appear as × below the axis, rather than as zero. Ambiguous duplicate time coordinates do not create connecting lines. Unknown unrecorded schedules are not inferred.
- First/latest observed weights and their difference are shown for each series within the current filters. Percent change is `(latest - first) / first × 100`; zero baseline, single-timepoint or ambiguous endpoints suppress the relevant comparison. Display rounding does not change original values available in the inspector and table.
- Click or Enter/Space on a point exposes its original time, value/missing reason and existing edit action. SVG labels reflow to the container width. The underlying table provides the accessible data alternative.

Verified local mouse flow, date/value editing link, single-timepoint filter and restoration, collapsed tables/filters, English/Korean and 600px layout. Tests cover unequal date intervals, explicit missing gaps, zero, duplicate times, separate metrics/replicates/mice/time representations, invalid dates and 75-point series beyond a table page. No research data or schema changes.

## Software guidance

Scientific Visualization skill principles informed missing-data handling, time spacing and accessible interaction. Reference: Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026). [Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065). Current arXiv record checked 2026-12-09 (v2).


Body weight display also breaks lines across intervals exceeding 14 days (2 weeks). Gray bands mark gaps between records and show their length; they do not insert missing-value records or infer measurements. All observed points and proportional recorded-date spacing remain intact. Explicit NULL records still use × and break the line independently. This presentation rule does not repair source dates; confirmed data corrections require audited preprocessing.
