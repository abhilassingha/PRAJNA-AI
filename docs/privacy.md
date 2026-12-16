# PRAJÑA Privacy

Use synthetic data only. The tool measures properties of a table under the classifications chosen by the reviewer. It cannot rule out re-identification, certify HIPAA or GDPR compliance, or predict a person's disclosure probability.

## Inputs and decisions

The engine reads an existing CSV or flat JSON import. Import limits still apply. Analysis adds a limit of 1.5 million cells and 120 characters per trimmed, Unicode-normalised heading. The engine rejects colliding normalised headings and unsafe control characters. Rows follow source order. Records start at 1 after the header and exclude blank CSV lines.

- JSON missing keys, null, empty and whitespace-only cells count as missing. Other cells are represented as text, including numeric and Boolean JSON values. Postal codes needing leading zeros must be strings. Distinct and duplicate checks compare these text values. Numeric strings with different formatting may form different groups.
- Type inference checks decimal syntax and ISO calendar dates. Plain decimals support up to 16 whole and 10 fractional digits. Direct and postal suggestions are treated as categorical to avoid reporting misleading averages. Numeric summaries use the mean and population standard deviation over observed entries.
- Heading rules, email and phone patterns and date recognition suggest classifications. Unknown columns require review. Suggestions may miss names or identifiers inside notes, misread long numbers as phones or misclassify clinical codes. Review all fields, including headers. Remove unchecked free text. The source preview is visually hidden until selected but is already present in browser memory.
- Direct fields must be removed. Quasi-identifiers define groups. Sensitive fields receive per-attribute checks. Reviewers can change roles, remove additional fields and change grouping. Reclassifying a possible identifier can expose it in outputs.

## Processing order

1. Remove selected columns. Keep at least one field. Convert dates in YYYY-MM-DD format to years or age bands using completed years on the saved UTC run date. Ages are grouped in consecutive whole-year bands starting at zero. Numeric intervals start at multiples of the width and exclude the upper bound. Prefixes retain the first selected characters after trimming. A prefix may expose an entire short code.
2. Count each transformed value within its column. Blank non-missing values with frequencies below the configured threshold. Zero disables masking. Report masked cells before row removal.
3. Group on retained quasi-identifiers. Optionally discard every record in groups smaller than the chosen k. If none remain, the report stays available and data downloads are disabled.
4. Optional record tokens use a per-dataset random key and HMAC-SHA256 over the original row index, truncated to 128 bits. Tokens are stable across repeat runs on that import. They identify rows, not people. They allow linkage and make the output pseudonymised. They are excluded from group and utility checks. Key material remains in the host database. No mapping or key is exported.
5. Save the latest configuration, processing time, key and direct-cell count per dataset. Reopening a result replays the plan in memory using the installed engine and original file. Downloads use the saved run. Later software changes can affect replay, so retain any reports needed for comparison. Deleting the source cascades to the saved plan.

## Interpreting results

| Measure | Calculation and limits |
| --- | --- |
| Minimum k | Smallest group of identical selected quasi-identifier tuples. Blanks group together. Before uses all classified quasi-identifiers, after uses those retained. Direct fields are excluded even before removal, so the original score alone cannot represent disclosure risk. |
| Target coverage | Rows in groups at least as large as the target divided by rows at that stage. Duplicate records count individually. Multiple rows may describe one person. No remaining grouping fields or no rows means group metrics are unavailable. |
| Distinct l | Minimum number of distinct observed sensitive values across groups, separately per attribute. An all-missing group has zero. It ignores similarity, prevalence and joint disclosure across attributes. |
| Categorical t | Maximum over groups of half the sum of absolute differences between group and stage-wide category frequencies. Missing is a category. Zero means identical distributions and one means disjoint support. All-missing attributes have no distance. Numeric and date fields get no t unless converted to categorical intervals. No ordered or semantic distance is inferred. |
| Utility | Retained rows and original columns divided by input totals. Missingness uses all original cells before and retained columns after. Numeric changes compare means and population SD. Categorical total variation compares label frequencies over original and retained rows. Recoding can produce a distance of one even when a generalised value remains useful. |
| Cell loss | One minus the fraction of original cells that survive unchanged. Rows, columns and changed values count once. This indicator cannot estimate fitness for a specific analysis. |

The dashboard counts distinct datasets with a saved assessment, original rows across those datasets and non-missing cells classified as direct in the latest runs. Re-running a file replaces its contribution. The quality score remains unavailable.

## Handling exports

CSV uses UTF-8 with a BOM and quotes every field. Potential formula prefixes in non-numeric cells receive an apostrophe. Import codes as text in spreadsheet software to preserve leading zeros. JSON preserves text with null for missing fields. Exports that would repeat over 48 MiB of JSON keys require shorter headings or CSV. Downloads travel in chunks through the existing Streamlit connection. The app uses memory for generated files and does not write output copies to disk.

The PDF includes column names and aggregate statistics. Characters outside the PDF font encoding appear as escaped Unicode. Small counts, uncommon combinations, precise statistics, headings, source order and external information may expose individuals. Inspect the report as well as the data before any sharing. Downloaded files remain on the recipient's device after project deletion.
