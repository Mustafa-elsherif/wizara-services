# Security

Report a problem privately through **Security → Report a vulnerability** on this repository.

- **Pinned data.** The source file is downloaded only from a fixed commit of a public GitHub copy, read up to 64 MB, and refused unless its SHA-256 matches.
- **A locked database.** The file is read into an in-memory DuckDB, after which access to other files and the network is switched off and the setting is locked. A test proves it. Queries that take user input, such as a complaint or borough, pass it as a parameter, never as SQL text.
- **No code in model files.** Nothing is pickled; the model is retrained from the data.
- **A static page.** The dashboard loads one JSON file from its own site under a content policy that blocks other scripts, styles and connections. All text is inserted as text, never as markup; the address only selects an agency from the listed ones.
- **People.** The file holds no names. It does hold addresses of the places complained about; Wizara never reads or shows them.
