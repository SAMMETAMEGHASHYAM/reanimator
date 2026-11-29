# Tech Stack

## Backend
- **Python 3.12** — primary implementation language
- **FastAPI** — HTTP API layer
- **pytest + Hypothesis** — unit and property-based testing
- **GnuCOBOL (`cobc`)** — ground truth reference; all equivalence checks run COBOL through `cobc`

## Numeric Precision
- **Never use `float`**; all numeric work must use `decimal.Decimal`

## Security
- Only parser-accepted COBOL code is ever compiled or executed; arbitrary input must not reach `cobc`

## Frontend
- **React + Vite + TypeScript**

## Deployment
- **Docker**
