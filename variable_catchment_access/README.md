# Variable Catchment Access for QGIS

Run the variable two-step floating catchment area (V2SFCA) method of [Luo and Whippo (2012)](https://doi.org/10.1016/j.healthplace.2012.04.002) with your own demand, supply, and travel-time data. The tool runs offline and does not need additional packages.

## Try the included example

1. Install the ZIP from **Plugins → Manage and Install Plugins → Install from ZIP** in QGIS 3.44.
2. Extract the `examples` directory. Load the three CSVs as vector tables using the OGR provider. Keep each CSVT next to its CSV so numeric fields are correctly typed.
3. Run **Variable Catchment Access → Spatial accessibility → Variable two-step floating catchment areas**. Match demand, supply, and OD to the corresponding tables, accept their default column names, set base population to **200**, ratio threshold to **0.011**, and maximum catchment time to **20** minutes.
4. The supply catchment times for X and Y are 12 and 10 minutes. Demand locations A, B, and C have catchment times of 10, 12, and 20 minutes. C has no recorded connection and is flagged below threshold, with score zero.

## Input and output

Provide unique nonempty location IDs, nonnegative population and capacity, and at most one row per demand–supply pair. Use travel times in minutes in the direction from demand to supply. Missing pairs are treated as unreachable. Model settings include separate population and ratio thresholds, the initial time, the time increment, the search cap, and the decay parameter.

The output is a table. Filter by `role` and join `location_id` to the matching source layer. For supply rows, `score` is a distance-weighted supply-to-population ratio. For demand rows it is the sum of the reachable providers' weighted contributions. A false `threshold_met` means the search ended at the cap without meeting the requirement.

First select facility radii from cumulative population and demand radii from cumulative unweighted supply-to-population ratios. The final weighted calculation divides each chosen radius into three equal time bands. The population threshold is inclusive and the ratio threshold must be exceeded. Travel-time boundaries include all equal-time pairs.

The defaults follow the article's illustrative setup. Thresholds require local justification. This developer release has a synthetic, hand-checkable example. The original Chicago case study was not reproduced.

License: GPL-2.0-or-later.
