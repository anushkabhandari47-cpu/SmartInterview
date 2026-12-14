# Security Documentation

## 1. Authentication and Authorization

SmartInterview uses bcrypt password hashing with 12 salt rounds, as implemented in `app/core/security.py`.

JWT authentication uses the HS256 signing algorithm through PyJWT.

Admin endpoints under `/api/admin/*` use role-based authorization checks.

## 2. Secret Management

The application loads `SECRET_KEY` from the `.env` configuration.

For local development, if the key is unavailable, the application can generate a key and store it in the git-ignored `.secret_key` file.

Never commit `.env`, `.secret_key`, passwords, API keys, or other credentials.

## 3. Document Upload Validation

Supported document extensions include:

- PDF
- DOCX
- TXT
- Markdown (`.md`)

PDF processing includes resource limits:

| Limit | Value |
|---|---:|
| Maximum PDF pages | 100 |
| Maximum OCR pages | 40 |
| Maximum document size | 25 MiB |
| Maximum pixels per page | 12 million |
| Maximum processing time per page | 20 seconds |
| Maximum processing time per document | 180 seconds |

These limits help control resource consumption during document processing.

## 4. Code Execution Security

Python code execution uses Docker-based isolation when Docker is available.

Java and JavaScript execution use local execution with timeout limits.

Local execution should not be considered equivalent to a fully isolated sandbox. Avoid running untrusted code in environments without appropriate operating-system-level restrictions.

## 5. Environment Configuration

- Keep secrets in local environment configuration.
- Do not upload `.env` or `.secret_key` to GitHub.
- Use `.env.example` as a template without real credentials.
- Rotate exposed credentials immediately.

## 6. Security Limitations

Security protections depend on the actual runtime configuration and available services.

In particular, Docker-based isolation depends on Docker being available and correctly configured. Timeout limits alone do not provide complete process isolation.

## 7. Recommended Future Improvements

- Add rate limiting to authentication endpoints.
- Add stricter upload content validation.
- Review CORS and production cookie configuration.
- Use dedicated isolated containers for all untrusted code execution.
- Perform periodic dependency and security audits.

These recommendations are not claims that the features are already implemented.
