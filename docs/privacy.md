# PRAJÑA Privacy

Use synthetic data only. The tool measures properties of a table under the classifications chosen by the reviewer. It cannot rule out re-identification, certify HIPAA or GDPR compliance, or predict a person's disclosure probability.

## Inputs and decisions

The engine reads an existing CSV or flat JSON import. Import limits still apply. Analysis adds a limit of 1.5 million cells and 120 characters per trimmed, Unicode-normalised heading. The engine rejects colliding normalised headings and unsafe control characters. Rows follow source order. Records start at 1 after the header and exclude blank CSV lines.

- JSON missing keys, null, empty and whitespace-only cells count as missing. Other cells are represented as text, including numeric and Boolean JSON values. Postal codes needing leading zeros must be strings. Distinct and duplicate checks compare these text values. Numeric strings with different formatting may form different groups.
- Type inference checks decimal syntax and ISO calendar dates. Plain decimals support up to 16 whole and 10 fractional digits. Direct and postal suggestions are treated as categorical to avoid reporting misleading averages. Numeric summaries use the mean and population standard deviation over observed entries.
- Heading rules, email and phone patterns and date recognition suggest classifications. Unknown columns require review. Suggestions may miss names or identifiers inside notes, misread long numbers as phones or misclassify clinical codes. Review all fields, including headers. Remove unchecked free text. The source preview is visually hidden until selected but is already present in browser memory.
- Every field classified as direct must be removed. The server rejects any other transformation for it. Quasi-identifiers define groups. Sensitive fields receive per-attribute checks.
- Changing a flagged direct field to a different role defaults to removal. If the suggestion is wrong, choose the correct role, select the intended transformation and confirm the false positive for that field. Changing the role or method resets the confirmation. Retained fields may expose identifiers if the reviewer makes a mistake. Older plans that retained a flagged field without confirmation require review before replay or export.

## Processing order

1. Remove selected columns. Keep at least one field. Convert dates in YYYY-MM-DD format to years or age bands using completed years on the saved UTC run date. Ages are grouped in consecutive whole-year bands starting at zero. Numeric intervals start at multiples of the width and exclude the upper bound. Prefixes retain the first selected characters after trimming. A prefix may expose an entire short code.
2. Count each transformed value within its column. Blank non-missing values with frequencies below the configured threshold. Zero disables masking. Report masked cells before row removal.
3. Group on retained quasi-identifiers. Optionally discard every record in groups smaller than the chosen k. If none remain, the report stays available and data downloads are disabled.
4. Optional record tokens use a per-dataset random key and HMAC-SHA256 over the original row index, truncated to 128 bits. Tokens are stable across repeat runs on that import. They identify individual source rows and can link exports from the same import. Treat tokenised output as **pseudonymised** and protect it from unauthorised access. Removing tokens alone cannot establish anonymity. They are excluded from group and utility checks. Key material remains in the host database. No mapping or key is exported.
5. Save the latest configuration, processing time, key and direct-cell count per dataset. Reopening a result replays the plan in memory using the installed engine and original file. Downloads use the saved run. Later software changes can affect replay, so retain any reports needed for comparison. Deleting the source cascades to the saved plan.

## Interpreting results

| Measure | Calculation and limits |
| --- | --- |
| Minimum k (k-anonymity) | Smallest group of identical selected quasi-identifier tuples. Blanks group together. Before uses all classified quasi-identifiers, after uses those retained. Direct fields are excluded even before removal, so the original score alone cannot represent disclosure risk. |
| Target coverage | Rows in groups at least as large as the target divided by rows at that stage. Duplicate records count individually. Multiple rows may describe one person. A group can meet k even when all members share the same diagnosis. Removing small groups can improve coverage while excluding rare cases and biasing the retained data. |
| Distinct l-diversity | Minimum number of distinct observed sensitive values across groups, separately per attribute. An all-missing group has zero. It ignores similarity, prevalence and joint disclosure across attributes. |
| Categorical t-closeness | Maximum over groups of half the sum of absolute differences between group and stage-wide category frequencies. Missing is a category. Zero means identical distributions and one means disjoint support. All-missing attributes have no distance. Numeric and date fields get no t unless converted to categorical intervals. The measure treats every pair of different labels as equally distant. It cannot capture category order, clinical similarity or correlations between separate attributes. Suppression changes the reference population, so a lower t alone cannot prove improved safety. |
| Utility | Retained rows and original columns divided by input totals. Missingness uses all original cells before and retained columns after. Numeric changes compare means and population SD. Categorical total variation compares label frequencies over original and retained rows. Recoding can produce a distance of one even when a generalised value remains useful. |
| Cell loss | One minus the fraction of original cells that survive unchanged. Rows, columns and changed values count once. This indicator cannot estimate fitness for a specific analysis. |

Empty groups never count toward k. With no rows or no grouping fields, group metrics are unavailable. When all retained grouping values are missing, all records match on blanks. The app warns about this case. Missing sensitive values never add to l. For categorical t, a group containing only blanks is compared with the full distribution including blanks, while a field missing from every row has no t score.

For example, in a four-row table with two equal groups, suppose the first group has two cases of A and the second has one A and one B. Minimum k is 2 and minimum distinct l is 1. The overall distribution is 75% A and 25% B. Each group's total variation distance is 0.25, so the maximum t is 0.25. These are descriptive statistics under the selected grouping. They cannot establish a universal probability of re-identification.

The dashboard counts distinct datasets with a saved assessment, original rows across those datasets and non-missing cells classified as direct in the latest runs. Re-running a file replaces its contribution. The quality score remains unavailable.

## Handling exports

CSV uses UTF-8 with a BOM and quotes every field. Potential formula prefixes in non-numeric cells receive an apostrophe. Import codes as text in spreadsheet software to preserve leading zeros. JSON preserves text with null for missing fields. Exports that would repeat over 48 MiB of JSON keys require shorter headings or CSV. Downloads travel in chunks through the existing Streamlit connection. The app uses memory for generated files and does not write output copies to disk.

The PDF includes column names and aggregate statistics. Characters outside the PDF font encoding appear as escaped Unicode. Small counts, uncommon combinations, precise statistics, headings, source order and external information may expose individuals. Inspect the report as well as the data before any sharing. Downloaded files remain on the recipient's device after project deletion.

## Verification and operating limits

The regression suite cross-checks group sizes, target coverage, distinct l and categorical t against a separate reference calculation on 9,330 small synthetic tables. It compares the original CSV and JSON bytes and SHA-256 digests before and after processing, reopening and all three export formats. Browser checks cover malformed uploads, invalid dates, false-positive review, pseudonymous tokens and multi-part downloads.

The app returns fixed validation messages and column positions for failed transformations. Unexpected processing errors return a generic message. The tests look for a synthetic marker in the Streamlit process output and browser console under the default configuration. This check does not cover debug tracing, third-party infrastructure logs, browser memory or backups. Keep the single-user instance private and use synthetic data only.
