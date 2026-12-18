# PRAJÑA SAFE · Synthea ingestion and release guide

## Input contract

Use the four unmodified synthetic ZIPs listed in [Mac setup](../MAC_SETUP_GUIDE.md). Choose **Privacy Engine → PRAJÑA SAFE**. Each session processes one archive at a time. The source format is explicit. STU3 and DSTU2 have separate mapping rules. FHIR Latest is excluded. There is no patient matching between archives, even if the number of patients or clinical codes happens to agree.

The client sends a selected file to the local Streamlit process. **Open local** reads the selected format's fixed filename from the configured directory. No arbitrary path is accepted from a client. The compressed byte limit is 24 MiB. The server allows a 35 MB widget envelope to accommodate base64. The archive stays compressed in memory until members are read. There is no extraction to a filesystem path.

- Up to 1,000 members and 512 MiB total declared uncompressed size. Each CSV is limited to 80 MiB, each JSON or XML document to 32 MiB, with at most 200-fold expansion. Stored and deflated ZIPs are accepted. Encrypted members, traversal paths, symbolic links, duplicate names and unexpected file extensions fail validation.
- Up to 5,000 patient rows, 500,000 rows per CSV table, 100 columns and 50,000 entries per FHIR Bundle. CSV processing yields between tables and after batches of 20,000 rows. Document processing yields after eight members. Cancellation takes effect at a processing boundary. A single large document still needs memory for its decoded tree.
- Incompatible documents, duplicate document keys, inconsistent CSV row widths and unresolved relationships are counted separately where possible. Structural failures such as broken ZIP data, invalid tables, ambiguous patient keys, CSV decoder errors or zero usable patients block processing. Check exclusions before interpreting totals. Error messages omit source values and member names.

## Source adapters

| Input | Schema, keys and linkage | Fields carried into analysis |
| --- | --- | --- |
| CSV | Discover the 18 supported Synthea table names by basename. Read UTF-8 patients.csv first. Require unique nonblank Id, then match PATIENT or PATIENTID. | Identity presence, demographics, earliest encounter start and event counts for linked rows. Select a coded condition only from a supported SNOMED CT system. |
| STU3 | One Patient per transaction or collection Bundle. Index fullUrl and resourceType/id aliases. Check string name.family, subject references and MedicationRequest. | First address, first name presence, identifier categories, demographics, linked Condition, Encounter, Procedure, Observation and MedicationRequest records. |
| DSTU2 | Check array name.family, patient links on Condition, Encounter and MedicationOrder, and subject on Procedure and Observation. | Same projection using the version-specific paths. MedicationOrder is counted separately from administrations. |
| C-CDA | One HL7 v3 ClinicalDocument with a single patientRole. Use the first id authority and extension or, when absent, a document digest. Reject DTDs, entities and external resolution. | Presence of patient and document elements, document years, supported section frequencies, demographics and section entry counts. Explicit negationInd=true entries are skipped for clinical counts. |

CSV schema suggestions combine table headers, identity patterns and the shared Privacy classifier. Types and value patterns sample up to 500 rows and patterns inspect up to 200 characters per value. Missing counts and SHA-256 duplicate-row comparisons span the valid rows of each table. Exact duplicate event rows remain in source totals. Patient IDs must be unambiguous. Schema fields outside the fixed projection cannot enter the release. Unknown resource types count under Other. JSON and XML inventories describe recognised structure, without narrative or names.

FHIR references are counted within each Bundle, never fetched. Unsupported or external targets are omitted. Unknown versions can share the same field shapes. Structural checks cannot certify an HL7 version. The supplied C-CDA sections map by code, including problems (11450-4), encounters (46240-8), procedures (47519-4), results (30954-2) and medications (10160-0). Presence of a section with no counted events produces zero. Missing sections yield blanks. These counts do not imply clinical equivalence across sources.

## Patient projection

The source remains authoritative. In memory each accepted row has a ZIP member ordinal plus a CSV data row or Bundle entry position. Member and Bundle positions are zero-based, CSV rows start at one. A C-CDA document has one target at position zero. The dashboard's small-class list refers to accepted patient rows in source order. Inspect the original archive for content outside the projection.

- Eight direct fields record presence of keys, names, national IDs, passports, licences, telecom, street address and other identifiers. Presence flags are locked for removal on both client and server. The direct-field count measures mapped categories, not the number of raw occurrences.
- Birth date, gender, postal code, US state and earliest encounter date are initial quasi-identifiers. State names become postal abbreviations. Unrecognised demographics can become blank.
- Sensitive fields are the first supported SNOMED CT condition in source order, plus counts of conditions, encounters, procedures, observations and medications. The code is not a primary diagnosis. Counts describe linked rows or supported entries and can include repeats.

Review the role and transformation of each editable field. The default plan keeps gender, groups age into decades using the UTC processing date, reduces postal codes to two characters, retains the first condition and groups encounters into intervals of ten. It removes other fields and suppresses groups below k = 3. Tokens start off. Review [the metric definitions and limitations](../PRIVACY_LIMITATIONS.md) before changing these choices.

## Releases and repeatability

1. **Preview** calculates an in-memory candidate. Changing rules clears the candidate in the interface. **Execute** confirms the candidate once. A completed receipt goes to the existing SQLite database. Interrupted or cancelled ingestion has no completed receipt.
2. The receipt records the source ZIP SHA-256 as dataset identifier, format, inventory, exclusions, run identifier, UTC timestamp, ordered configuration, metrics and generated file references. The SQLite table also tracks completion status. The source digest and format index supports reloading the last confirmed plan for those exact bytes. Reopen the original and preview again after reload. The workspace Reports page retains its existing project scope.
3. CSV contains only the released patient projection, with quoted values and spreadsheet formula protection. The optional FHIR JSON is a new collection Bundle containing pseudonymous Patient resources and at most one emitted Condition per retained patient. Patient gender, supported birth date or year and kept address components may be emitted. Age bands, geographic prefixes, counts, notes, unselected resources and links to them are excluded. New resource IDs are derived separately by resource type. Condition.subject (STU3) or Condition.patient (DSTU2) must resolve to a released Patient. No upstream network resolution occurs.
4. Acknowledgement and at least one remaining row are required for patient data. The PDF and JSON metadata summarise the run. Download metadata last to include hashes for the other files generated in that session. A generated-file reference records generation, not proof of a successful local save. Metadata cannot include a checksum of itself.
5. Preserve the source privately, its fingerprint, metadata, code version and processing date for audit. Age bands change with birthdays. Token stability also depends on the original archive bytes, input order, format and local secret. New run IDs, timestamps and regenerated PDFs can differ. The aggregate receipt excludes preview rows, tokens, raw keys and row-level small-group lists.

The shell, table transformations, statistical functions, PDF builder and SQLite transaction handling are shared with existing PRAJÑA AI modules. SAFE-specific code lives in `prajna/privacy/safe/` and `ui/safe.jsx`. See [validation](../HACKATHON_VALIDATION_REPORT.md) for the recorded archive results.
