# Data

## Source

New York City's 311 service requests, as published on NYC Open Data. The full dataset is tens of millions of rows and the city's portal is not reachable from the build machines, so Wizara uses the October 2013 extract that Julia Evans kept in her pandas cookbook:

| | |
|---|---|
| File | `cookbook/data/311-service-requests.csv` |
| Repository | [jvns/pandas-cookbook](https://github.com/jvns/pandas-cookbook), commit `69d3389e4d9fee6dcf8e59e4c91397e81da79163` |
| SHA-256 | `910a32c684435a8cc4d75e55abe2c6b8a1ba4af0724b06d3ca4dc9c76ce8a1a3` |
| Rows | 111,069 requests, one per row, 52 columns |
| Made | 4 October 2013 00:00 to 31 October 2013 02:08 |
| Taken | 31 October 2013 03:00:20, the latest time stamp in the file |

`wizara fetch` downloads the file from that exact commit, refuses anything over 64 MB or with a different hash, and loads ten columns into DuckDB. After loading, the database is locked: `enable_external_access=false` and `lock_configuration=true`, so no later query can read or write files. Sums run on one thread, so every run gives the same numbers.

## Columns used

| Column in the file | Name here | Notes |
|---|---|---|
| Unique Key | `id` | |
| Created Date | `created` | `MM/DD/YYYY hh:mm:ss AM` |
| Closed Date | `closed` | empty for requests still open |
| Due Date | `due` | empty for 71,830 requests |
| Agency | `agency` | 26 agencies |
| Complaint Type | `kind` | 165 types |
| Descriptor | `detail` | |
| Location Type | `place` | |
| Borough | `borough` | five boroughs and "Unspecified" (7,107) |
| Status | `status` | |

## What is wrong with it, and what Wizara does

| Problem | Requests | Handling |
|---|---|---|
| Closed before they were opened | 2,047 | Cannot be timed; set aside. Three were closed on 1 January 1900. |
| Closed in the same second they were opened | 4,646 | Kept as instant closures; most are street lights. |
| A date but no time (stamped exactly midnight) | 40,517 | Kept. Every housing (HPD) request and about half of the health ones; their waits are known only to the day, and the model is told which requests these are. |
| Still open when the file was taken | 50,799 | Kept as censored waits: each waited at least its age. Leaving them out is the main error Wizara exists to avoid. |
| Housing closures never longer than 4 days | all HPD | No housing request is recorded closed more than 4.0 days after it was made, while 72% of housing requests a week old are still open. |
| Housing closures go missing as requests age | all HPD | Of housing requests made the week of 7 October, 13% are closed; of those made the week of 21 October, 36%. Older requests have had longer to close, so this share should fall, not rise. The file is losing closures of older housing requests. |

The last two rows mean the housing waits in this project are longer than the real ones. They are kept, flagged on the page and in this document, rather than "fixed" with a guess. `wizara check` prints the cleaning report; `clean.closed_by_week()` gives the share closed by week for any agency.

## After cleaning

| | |
|---|---|
| Requests that can be timed | 109,022 |
| Closed | 58,223 |
| Still open | 50,799 |
| Requests with a due date that had passed | 26,170 |

## Licence

NYC Open Data is published under the city's open data terms of use, free to use with attribution. The cookbook copy is redistributed as is; Wizara does not include the file in its repository and downloads it on first use.
