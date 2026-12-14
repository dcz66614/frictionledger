# Third-party notices

FrictionLedger itself is MIT-licensed (see `LICENSE`). It depends on the
third-party Python distributions below, pinned in `requirements.lock`.
Licenses were verified at release freeze (P050-T012) from the installed
distributions' package metadata (`License-Expression` / `License` fields and
license classifiers) and, where the metadata carried only a classifier, from
the distribution's bundled license file. No third-party source code is copied
into this repository; the packages are used as installed dependencies only.

Direct dependencies (declared in `pyproject.toml`): Streamlit, Plotly, and
pytest (development/test only). Everything else is a transitive dependency of
those. The FrictionLedger calculation core imports only the Python standard
library; NumPy/Pandas/PyArrow appear solely as Streamlit transitive
dependencies and are not imported by product code.

| Distribution | Version | License | Role |
|---|---|---|---|
| altair | 6.4.0 | BSD-3-Clause | transitive (Streamlit) |
| anyio | 4.16.0 | MIT | transitive (Streamlit/Starlette) |
| attrs | 26.1.0 | MIT | transitive (pytest/jsonschema) |
| certifi | 2026.11.20 | MPL-2.0 | transitive (requests) |
| charset-normalizer | 3.5.3 | MIT | transitive (requests) |
| click | 8.5.1 | BSD-3-Clause | transitive (Streamlit/Uvicorn) |
| h11 | 0.16.0 | MIT | transitive (Uvicorn) |
| idna | 3.22 | BSD-3-Clause | transitive (requests) |
| iniconfig | 2.3.1 | MIT | transitive (pytest) |
| itsdangerous | 2.2.0 | BSD-3-Clause | transitive (Streamlit) |
| Jinja2 | 3.1.6 | BSD-3-Clause | transitive (Streamlit) |
| jsonschema | 4.26.0 | MIT | transitive (Streamlit) |
| jsonschema-specifications | 2025.9.1 | MIT | transitive (jsonschema) |
| MarkupSafe | 3.0.4 | BSD-3-Clause | transitive (Jinja2) |
| narwhals | 2.31.0 | MIT | transitive (Streamlit/Plotly) |
| numpy | 2.5.5 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 | transitive (Streamlit/Pandas) |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause | transitive (pytest/Streamlit) |
| pandas | 3.1.2 | BSD-3-Clause | transitive (Streamlit) |
| pillow | 13.0.0 | MIT-CMU | transitive (Streamlit) |
| plotly | 6.9.0 | MIT | **direct** (charts) |
| pluggy | 1.7.0 | MIT | transitive (pytest) |
| protobuf | 7.37.0 | BSD-3-Clause | transitive (Streamlit) |
| pyarrow | 26.0.1 | Apache-2.0 | transitive (Streamlit/Pandas) |
| pydeck | 0.9.4 | Apache-2.0 | transitive (Streamlit) |
| Pygments | 2.21.0 | BSD-2-Clause | transitive (pytest) |
| pytest | 9.2.0 | MIT | **direct** (dev/test) |
| python-dateutil | 4.0.0 | BSD-3-Clause | transitive (Pandas) |
| python-multipart | 0.0.34 | Apache-2.0 | transitive (Streamlit/Starlette) |
| referencing | 0.37.0 | MIT | transitive (jsonschema) |
| requests | 2.34.2 | Apache-2.0 | transitive (Streamlit) |
| rpds-py | 2026.9.1 | MIT | transitive (jsonschema) |
| starlette | 1.10.0 | BSD-3-Clause | transitive (Streamlit) |
| streamlit | 1.68.0 | Apache-2.0 | **direct** (web UI) |
| typing_extensions | 4.16.0 | PSF-2.0 | transitive |
| tzdata | 2026.6 | Apache-2.0 | transitive (Pandas) |
| urllib3 | 2.8.0 | MIT | transitive (requests) |
| uvicorn | 0.57.0 | BSD-3-Clause | transitive (Streamlit) |
| watchdog | 7.1.1 | Apache-2.0 | transitive (Streamlit) |
| websockets | 17.4 | BSD-3-Clause | transitive (Streamlit/Uvicorn) |

Notes on individual verifications:

- `itsdangerous` and `Jinja2` metadata carry a BSD classifier without a
  license expression; their bundled `LICENSE.txt` files (Pallets) are the
  BSD 3-Clause text, recorded above.
- `pydeck` metadata states "Apache License 2.0"; its bundled license file is
  the Apache License 2.0 text, recorded as Apache-2.0.
- `numpy` declares a compound expression covering its bundled components
  (BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0); reproduced verbatim.
- `packaging` is dual-licensed (Apache-2.0 OR BSD-2-Clause).
- `certifi` (MPL-2.0) is a data bundle of CA certificates used unmodified as
  a requests dependency; no MPL-licensed code is modified or redistributed
  in this repository.

Reference material consulted during design (backtesting.py issue/PR
discussions, NautilusTrader documentation, academic papers) is cited in
`PROJECT_BOOK.md` §15. No code from those projects is included; vectorbt in
particular is neither a dependency nor a source of copied code.
