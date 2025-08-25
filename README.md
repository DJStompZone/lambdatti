# SZBadge

A **dead-simple, fuzz-hardened text → SVG badge service** for AWS Lambda.  
Lightweight, dependency-free, and built to survive hostile input.

<!---
After deployment, I'll put a dynamic badge here showing the current version.
Maybe something meta and cheeky like "40% Valdezium"? I'll have to check my notes.
--->

## Features

- ✅ **Lambda Function URL** ready (no API Gateway needed)  
- ✅ **Dependency-free** (pure Python stdlib)  
- ✅ **Strict sanitizers** (regex + bounded ints)  
- ✅ **Safe defaults & limits** (length caps, clamping, fallbacks)

## Routes

### Path mode

```url
/badge/<label>/<message>?color=<hex>&labelColor=<hex>&style=<flat|plastic>&scale=<1-3>
```

#### Path Mode Example

```url
/badge/Hello/World?color=ff3e00&labelColor=444&style=plastic&scale=2
```

### Query mode

```url
/badge?label=<label>&message=<message>&color=<hex>&labelColor=<hex>&style=<flat|plastic>&scale=<1-3>
```

#### Query Mode Example

```url
/badge?label=Build&message=passing&color=4c1
```

## Parameters

| Param        | Type   | Default  | Notes                                |
|--------------|--------|----------|--------------------------------------|
| `label`      | string | *(req’d)*| Max 128 chars                        |
| `message`    | string | *(req’d)*| Max 256 chars                        |
| `color`      | hex    | `4c1`    | Background of right side             |
| `labelColor` | hex    | `555555` | Background of left side              |
| `style`      | enum   | `flat`   | Either `flat` or `plastic`           |
| `scale`      | int    | `1`      | Bounded to `[1–3]`                   |

## Local testing

### 0) Clone repo

```bash
git clone https://github.com/djstompzone/szbadge.git
cd szbadge
pip install .[dev]
```

### 1) Run inline harness

```bash
szbadge-demo
```

Generates `test.svg` next to the script.

### 2) Local HTTP server (optional)

```bash
pip install szbadge[dev]
szbadge-serve
# Visit http://localhost:8080/badge/Sup/Dude?color=ff3e00
```

> You can also package as a module and run `python -m szbadge` if you’ve set that up.

## Deploy to AWS Lambda

### 0) Prepare `trust.json` (assume role policy)

> **Note:** IAM policy docs use version `2012-10-17`, not a date in the future.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": { "Service": "lambda.amazonaws.com" },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

### 1) Create role & attach basic execution

```bash
aws iam create-role --role-name szbadge-exec \
  --assume-role-policy-document file://trust.json

aws iam attach-role-policy \
  --role-name szbadge-exec \
  --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
```

Grab the role ARN (used below):

```bash
aws iam get-role --role-name szbadge-exec --query "Role.Arn" --output text
```

### 2) Package code

```bash
zip -r code.zip szbadge/lambda_handler.py szbadge/config.py szbadge/render.py szbadge/utils.py
```

> Keep the deployment package minimal for fast cold starts, zip only the files Lambda needs.

### 3) Create function

```bash
REGION=us-east-2
ROLE_ARN="arn:aws:iam::<ACCOUNT_ID>:role/szbadge-exec"

aws lambda create-function \
  --function-name szbadge \
  --runtime python3.12 \
  --role "$ROLE_ARN" \
  --handler awslambda.lambda_handler \
  --zip-file fileb://code.zip \
  --region $REGION
```

### 4) Create a public **Function URL**

```bash
aws lambda create-function-url-config \
  --function-name szbadge \
  --auth-type NONE \
  --region $REGION

# allow public invoke via Function URL
aws lambda add-permission \
  --function-name szbadge \
  --statement-id FunctionURLAllowPublic \
  --action lambda:InvokeFunctionUrl \
  --principal "*" \
  --function-url-auth-type NONE \
  --region $REGION
```

Fetch your URL:

```bash
aws lambda get-function-url-config --function-name szbadge --region $REGION --query FunctionUrl --output text
```

### 5) Test

```bash
szbadge-test
```

**Full‑params "“"Valdezium" badge (percent-encoding included):**

```bash
szbadge-serve
# In browser or another terminal:
curl "http://localhost:8080/badge/40%25/Valdezium?color=dc143c&labelColor=b0b0b0&style=plastic&scale=3" -o valdezium.svg
```

## Security

Fuzz‑hardened by design:

- **Regex‑validated hex** (`^[0-9a-fA-F]{3,6}$`)
- **Bounded ints** (`scale` clamped to `[1–3]`)
- **Length caps** (`label ≤ 128`, `message ≤ 256`)
- **Escaped XML** before rendering
- **Safe defaults** for missing/invalid params
- **Stdlib‑only** to keep attack surface minimal

## Roadmap

- [ ] Optional PNG output (`?format=png`)
- [ ] Preset colors (`?preset=success|warning|danger|info`)
- [ ] Icons / emoji on left side (`?icon=github`)
- [ ] CloudFront cache layer for global perf
- [ ] Docker container image for local dev / testing

## License

MIT © 2025 DJ Stomp  
See the [LICENSE](LICENSE) file for details.
