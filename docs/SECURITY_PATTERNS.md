# Security check: patterns and sources

As of 2026-11-26. This page covers the sources `skills/harness-sync/security.py` follows beyond OWASP's LLM and
Agentic lists, the secret formats it recognises today, and 40 formats and checks to add later. How a run uses
the check is in [CURRENT_SKILL.md](CURRENT_SKILL.md#security-check).

The first version named its findings after the OWASP Top 10 for LLM Applications and the OWASP Top 10 for Agentic
Applications 2026. Four more sources were added on the same day:

| # | Pattern                                    | What it adds                                         | Built as                                                       |
|---|--------------------------------------------|------------------------------------------------------|----------------------------------------------------------------|
| 1 | The lethal trifecta / Agents Rule of Two   | one combination finding per project                  | script check `rule-of-two`; Claude checks its uncertain parts  |
| 2 | OWASP MCP Top 10 and the MCP security guides | risk names for MCP findings; a tool-poisoning check | labels in the script; tool poisoning is Claude's check         |
| 3 | CWE                                        | a weakness type on every finding                     | a label on every finding                                       |
| 4 | More secret formats                        | 32 more formats (Azure, Microsoft, Google Cloud, build tools, registries and databases first, chosen with a survey of the team's repositories), wider matching for secret names, connection URLs, PGP keys and Slack tokens, and credential files found by name | patterns in the script |

## 1. The lethal trifecta and the Agents Rule of Two

Prompt injection has no reliable fix yet. An agent that can do all three of these in one session, with no person
approving, can be talked into leaking data by one hidden instruction in a web page, ticket or email:

- read text that other people wrote;
- reach private data;
- send data out, or change things.

Simon Willison called the combination of private data, untrusted content and external communication the "lethal
trifecta". Meta's Agents Rule of Two widens the third part to "change state" and gives the rule: an agent gets at
most two of the three without a person approving.

**What the script counts as each part**, from the allow rules, hooks and findings of the user level and the project
together:

| Part                              | Counted from                                                                                                                                                                                         | Certain?                                                      |
|-----------------------------------|------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------|
| Reads text others write           | `WebFetch` for any site; `WebSearch`; network commands with a wildcard (`curl`, `wget`, `ssh`, `scp`...); `gh`, `glab` or `az` with a wildcard; session-start and prompt hooks that fetch from the network; MCP tools of servers named like trackers, mail, chat, wikis, browsers or search | yes, except MCP tools (judged by name) and shell rules inside the sandbox |
| Reaches private data              | secrets in the project's own harness files and its memory; `additionalDirectories` with a whole drive or the home folder; MCP tools of servers named like databases, trackers, mail, drives or cloud accounts | project secrets yes; a user-level secret only from CLAUDE.md or a rule file; MCP tools by name |
| Sends data out or changes things  | `WebFetch` for any site (a web address can carry data); network commands with a wildcard; `git push` or `git` with a wildcard; `gh`, `glab` or `az` with a wildcard; MCP tools whose first verb acts (create, edit, send, navigate, click...); whole-server rules for servers that can act | as above                                                      |

**Rules:**

- A deny rule cancels the allow rule it matches.
- When the sandbox is on, shell rules count as uncertain.
- A tool is judged by the first verb in its name: `get_work_item_type` reads, `browser_type` acts.
- Rules that allow any command, any script interpreter, or bypass mode are reported on their own and left out here.
- When the user level alone has all three, the finding appears once at the user level, not in every project.
- **High** when each part rests on at least one certain reason; **Medium** when a part is a guess.

During the review, Claude checks the guessed parts against the tools that the connected MCP servers really have.

**Limits:** the script sees only names in allow rules, not what a server does. Ordinary project files are always
readable by Claude, so private data in project code (rather than in harness files) isn't counted.

## 2. OWASP MCP Top 10 and the MCP security guides

The OWASP MCP Top 10 is a 2025 edition that its roadmap called a beta on 2026-11-26, so its names can still
change. How the check covers each risk:

| Risk                                                     | Covered by                                                                                 |
|----------------------------------------------------------|--------------------------------------------------------------------------------------------|
| MCP01 Token Mismanagement & Secret Exposure              | `secret-in-config`, `mcp-plain-http`                                                       |
| MCP02 Privilege Escalation via Scope Creep               | not checked; idea: flag allow rules for every tool of a server (`mcp__server__*`)          |
| MCP03 Tool Poisoning                                     | `mcp-unpinned` (tools can change after approval); Claude reads the tool descriptions of connected servers and reports instructions hidden there as High |
| MCP04 Software Supply Chain Attacks & Dependency Tampering | `mcp-unpinned`, `third-party-plugins`                                                    |
| MCP05 Command Injection & Execution                      | not checked: it happens inside the server's code                                           |
| MCP06 Prompt Injection via Contextual Payloads           | `rule-of-two`                                                                              |
| MCP07 Insufficient Authentication & Authorization        | not checked: server side                                                                   |
| MCP08 Lack of Audit and Telemetry                        | not checked: server side                                                                   |
| MCP09 Shadow MCP Servers                                 | `all-project-mcp-approved`                                                                 |
| MCP10 Context Injection & Over-Sharing                   | not checked                                                                                |

Two guides are used as background: the OWASP MCP Security Cheat Sheet and the MCP specification's security best
practices. The check follows their client-side advice: pin versions, read tool descriptions before trusting a
tool, and don't treat an available tool as consent for every call. Their server-side advice (token passthrough,
confused deputy, session hijacking) is about how a server is built, which configuration files don't show.

## 3. CWE weakness types

Every finding carries a CWE weakness type, the standard catalogue that security teams use to track findings. The
report shows it only in each row's folded details.

| Check                                                                                                                                       | CWE                                                                                      |
|---------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------|
| `secret-in-file`                                                                                                                            | CWE-798 Use of Hard-coded Credentials                                                    |
| `secret-in-config`                                                                                                                          | CWE-798; CWE-312 Cleartext Storage of Sensitive Information                              |
| `bypass-mode`, `agent-bypass`, `text-skip-permissions`                                                                                      | CWE-250 Execution with Unnecessary Privileges                                            |
| `skip-bypass-prompt`                                                                                                                        | CWE-356 Missing User Interaction for Potentially Unsafe Action                           |
| `any-shell-command`, `interpreter-allowed`, `network-command-allowed`, `destructive-command-allowed`, `write-anywhere`, `wide-folder-access`, `skill-any-shell` | CWE-732 Incorrect Permission Assignment for Critical Resource         |
| `fetch-any-site`, `hook-outside-text`, `outside-instructions`                                                                               | CWE-1427 Improper Neutralization of Input Used for LLM Prompting                         |
| `all-project-mcp-approved`, `hook-script-in-temp`                                                                                           | CWE-829 Inclusion of Functionality from Untrusted Control Sphere                         |
| `mcp-unpinned`, `hook-download-run`, `text-download-run`                                                                                    | CWE-494 Download of Code Without Integrity Check                                         |
| `mcp-plain-http`                                                                                                                            | CWE-319 Cleartext Transmission of Sensitive Information                                  |
| `hook-eval`                                                                                                                                 | CWE-95 Improper Neutralization of Directives in Dynamically Evaluated Code ('Eval Injection') |
| `third-party-plugins`                                                                                                                       | CWE-1357 Reliance on Insufficiently Trustworthy Component                                |
| `rule-of-two`                                                                                                                               | CWE-1427; CWE-200 Exposure of Sensitive Information to an Unauthorized Actor             |

CWE 5.0 renamed CWE-356 on 2026-10-28. Its old name was "Product UI does not Warn User of Unsafe Actions".

## 4. Secret formats

### How secrets are found today

- **Known formats** (table below): anywhere in a line of a scanned file, and in MCP `env` and `headers` values,
  arguments and URLs.
- **Assigned values:** a name that is, or ends in, `password`, `secret`, `token`, `api_key`, `access_key`, `pat`
  or similar, followed by `=` or `:` and a value of 8 or more characters with a digit. The name can be part of a
  longer one after `_`, `-`, `.` or a camelCase step (`DB_PASSWORD`, `x-api-key`, `artifactoryPassword`), and it
  can be a quoted JSON key. Words that merely end in the same letters (`compat`, `keypassword`) don't count. These
  are reported as a "possible secret", at most High until Claude confirms them.
- **Key names:** in settings `env` and in MCP `env` and `headers`, a key named like a token, secret, password, API
  key, credential or cookie that holds a literal value is reported as a secret.
- **MCP specifics:** `--token=` and `--api-key=` style arguments; `token=`, `key=` and `sig=` in server URLs; a
  literal `Authorization` header.
- **Credential files by name:** `.netrc`, `.pgpass`, `.git-credentials`, `id_rsa` and other SSH private keys,
  `*.ppk`, `*.pfx`, `*.p12`, `*.jks` and `*.keystore` in skill and hook folders are reported without being read.
  They count as a possible secret.
- **Which files are read:** in skill folders, text kinds by extension (scripts, Markdown, JSON, YAML, XML,
  `.properties`, `.config`, `.gradle`, `.sql`, `.java`, `.cs`, `.pem`, `.key` and more) and, by name, files with no
  extension: `.env` and `.env.*`, `.npmrc`, `.pypirc`, `Dockerfile`, `Containerfile`, `Makefile`, `Jenkinsfile`.
  In hook folders, every file.
- **Skipped:** placeholders (`<...>`, `***`, `changeme`, `your-...`, `example...`, and the token styles of
  deployment tools: `@@NAME@@`, `#{NAME}#`, `__NAME__`) and references (`${VAR}`, `%VAR%`, `$VAR`, `env:`,
  `op://`, `keychain:`). A backslash ends a URL's user, password or an assigned value, so a string literal with
  `\n` escapes (`host:8080\nuser=...\npassword=@@X@@`) is not read as one long password.
- **Severity:**
  - a known format in a file tracked in a git repository with a remote is Critical, since it is treated as exposed;
  - a secret in a committed file is High;
  - a possible secret is at most High.
- **Never shown:** the script names the key and the kind of secret, never the value.

Five gaps were found while this page was written and fixed the same day, with test lines for each and lines that
must stay quiet. Files with no extension (`.env`, `.npmrc`, `Dockerfile`) were not read at all before the same
day's fix.

- names joined with `_`, in camelCase, or quoted as JSON keys;
- connection URLs with an empty user name (`redis://:password@host`);
- PGP private key blocks;
- Slack app-level and configuration tokens (`xapp-`, `xoxe.xoxp-`);
- passwords in SQL Server, ADO.NET and ODBC connection strings, now reported as a sure secret.

### Known formats today (43)

| Kind                                  | Recognised by                                                                                     | Added          |
|---------------------------------------|---------------------------------------------------------------------------------------------------|----------------|
| GitHub token                          | `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_` + 36 characters, or `github_pat_`                          | first version  |
| Anthropic API key                     | `sk-ant-`                                                                                         | first version  |
| API key in the `sk-` style            | `sk-` or `sk-proj-` + 32 characters (OpenAI, and services that copy the style, such as `sk-or-`)  | first version  |
| Slack token                           | `xoxb-`, `xoxp-`, `xoxa-`, `xoxe-`, `xoxr-`, `xoxs-`; app-level `xapp-` and configuration `xoxe.xoxp-` since 2026-11-26 | first version |
| AWS access key ID                     | `AKIA` or `ASIA` + 16 characters                                                                  | first version  |
| Google API key                        | `AIza` + 35 characters                                                                            | first version  |
| GitLab personal access token          | `glpat-`                                                                                          | first version  |
| Atlassian API token                   | `ATATT3`                                                                                          | first version  |
| Private key                           | `-----BEGIN ... PRIVATE KEY-----` (RSA, EC, OpenSSH, DSA, encrypted, plain); PGP `... PRIVATE KEY BLOCK-----` since 2026-11-26 | first version |
| JSON Web Token                        | `eyJ` + three dot-separated parts                                                                 | first version  |
| Password in a connection URL          | `scheme://user:password@host`; an empty user name (`redis://:password@host`) since 2026-11-26     | first version  |
| Password in a database connection string | `Password=` or `Pwd=` in a `;`-separated string that also names a server (`Server=`, `Data Source=`, `Host=`, `Address=`): SQL Server, ADO.NET, ODBC | 2026-11-26 |
| Azure storage, Service Bus or Event Hubs key | `AccountKey=` or `SharedAccessKey=` + 30 or more base64 characters                         | 2026-11-26     |
| Azure shared access signature (SAS)   | `sig=` + 30 or more characters in an address (also Power Automate and Logic Apps trigger addresses) | 2026-11-26   |
| Microsoft Entra client secret         | 3 characters, a digit, `Q~`, then 31 to 34 characters                                             | 2026-11-26     |
| Azure DevOps token                    | 84 characters with the `AZDO` signature near the end (format to confirm, see below)              | 2026-11-26     |
| Azure DevOps token, older format      | 52 characters of `a-z` and `2-7`, after a name containing `azure`, `devops`, `azdo`, `ado` or `pat` | 2026-11-26   |
| Microsoft Teams webhook address       | `<tenant>.webhook.office.com/webhookb2/.../IncomingWebhook/...`                                   | 2026-11-26     |
| Slack webhook address                 | `hooks.slack.com/services/...` or `/workflows/...`                                                | 2026-11-26     |
| Stripe key                            | `sk_live_`, `sk_test_`, `rk_live_`, `rk_test_`                                                    | 2026-11-26     |
| npm token                             | `npm_` + 36 characters                                                                            | 2026-11-26     |
| PyPI token                            | `pypi-AgEIcHlwaS5vcmc` + 50 or more characters                                                    | 2026-11-26     |
| Hugging Face token                    | `hf_` + 34 or more characters                                                                     | 2026-11-26     |
| SendGrid API key                      | `SG.` + 22 characters + `.` + 43 characters                                                       | 2026-11-26     |
| Google OAuth client secret            | `GOCSPX-` + 28 characters                                                                         | 2026-11-26     |
| Google Cloud service-account key      | `"private_key": "-----BEGIN` in a key file (one finding per file, on the key's line)              | 2026-11-26, survey |
| Google Cloud service-account key, base64 | base64 of `{"type": "service_account"` in its four usual layouts, as used in `_json_key_base64` registry logins | 2026-11-26, survey |
| Google OAuth access token             | `ya29.` (also in `.npmrc` lines for Artifact Registry)                                            | 2026-11-26, survey |
| Google OAuth refresh token            | `1//` + 40 or more characters (gcloud and application-default credentials)                        | 2026-11-26, survey |
| Password in an XML file               | `<password>`, `<passphrase>`, `<keyStorePassword>` and namespaced tags such as `<wsse:Password Type="...">` with a literal value: Maven `settings.xml`, WildFly datasources, SOAP WS-Security | 2026-11-26, survey |
| Password in a WildFly credential reference | `clear-text="..."`                                                                           | 2026-11-26, survey |
| NuGet feed password                   | `<add key="ClearTextPassword" value="...">` in `NuGet.config` (Azure Artifacts feeds)             | 2026-11-26, survey |
| npm registry credential               | `_authToken=`, `_auth=` or `_password=` in `.npmrc` (Azure Artifacts and Artifact Registry feeds) | 2026-11-26, survey |
| Docker registry login                 | `"auth": "<base64 user:password>"` in a Docker `config.json`                                      | 2026-11-26, survey |
| Registry or cloud login with a password argument | `docker`, `podman`, `helm`, `oras` or `az` `login ... -p <value>` or `--password <value>` (not `--password-stdin`, not `$VAR`) | 2026-11-26, survey |
| JFrog Artifactory API key             | `AKCp` + 60 or more characters                                                                    | 2026-11-26, survey |
| JFrog Artifactory reference token     | `cmVmdGtu` + 50 or more characters                                                                | 2026-11-26, survey |
| Password in an Oracle connect string  | `jdbc:oracle:thin:user/password@...` and `sqlplus user/password@db`                               | 2026-11-26, survey |
| Password in a JDBC URL                | `;password=`, `?password=` or `&password=` in a `jdbc:` address (SQL Server, PostgreSQL, MySQL)   | 2026-11-26, survey |
| AWS secret access key                 | 40 characters after `aws_secret_access_key` or `AWS_SECRET_ACCESS_KEY`                            | 2026-11-26, survey |
| Azure DevOps token in a git address   | `https://<40 to 90 characters>@dev.azure.com/...` or `@<org>.visualstudio.com` (an organisation name as the user stays quiet) | 2026-11-26, survey |
| Basic login in an Authorization header | `Authorization: Basic <base64 user:password>`                                                    | 2026-11-26, survey |
| Token in an Authorization header      | `Authorization: Bearer <token>` with a literal token (not `$TOKEN`)                               | 2026-11-26, survey |

The newer Azure DevOps token pattern was written from memory of Microsoft's announcement. On 2026-11-26 it matched
a real token in a local MCP config (84 characters, `AZDO` at characters 77-80), so the format is confirmed; the
value was never shown.

### 40 to add later

The **Kind** column says how sure a match is:

- **Prefix:** a fixed prefix, so false alarms are rare.
- **Context:** needs a key name, a file type or a nearby word.
- **Confirm:** check the issuer's published format before adding it. For Microsoft keys, that means the rules in
  Microsoft's open-source `security-utilities` library.

**A. Microsoft and Azure**

| #  | What                                         | How it is recognised                                                                          | Why it matters here                                   | Kind              |
|----|----------------------------------------------|-----------------------------------------------------------------------------------------------|-------------------------------------------------------|-------------------|
| 1  | NuGet.org API keys                           | `oy2` + 43 lowercase letters and digits                                                       | publishing .NET packages         | Prefix            |
| 2  | Azure Functions keys                         | newer keys carry the `AzFu` signature                                                         | function URLs with `code=` are often pasted in notes  | Confirm           |
| 3  | Azure Container Registry passwords           | newer passwords carry the `+ACR` signature                                                    | registry logins in pipelines                          | Confirm           |
| 4  | Azure Cosmos DB keys outside a connection string | newer keys carry the `ACDb` signature                                                     | today only `AccountKey=` inside a connection string is found | Confirm    |
| 5  | Azure AI services and Azure OpenAI keys      | 32 hex characters next to `api-key`, `AZURE_OPENAI_API_KEY` or `Ocp-Apim-Subscription-Key`; newer keys are longer and carry a signature | AI agents and MCP servers carry them | Context, Confirm |

**B. Google** (the team works in Google Workspace and uses `gcloud`)

| #  | What                                  | How it is recognised                                                                        | Why it matters here                                       | Kind    |
|----|---------------------------------------|---------------------------------------------------------------------------------------------|-----------------------------------------------------------|---------|
| 6  | Google Chat webhook addresses         | `chat.googleapis.com/v1/spaces/<id>/messages?key=...&token=...`                             | scripts post to Chat spaces                               | Prefix  |
| 7  | Google app passwords                  | 16 letters, often in four groups of four, next to SMTP settings or `app_password`           | mail-sending scripts                   | Context |

**C. Developer tools and build**

| #  | What                                 | How it is recognised                                                                | Why it matters here                         | Kind    |
|----|--------------------------------------|-------------------------------------------------------------------------------------|---------------------------------------------|---------|
| 8  | Docker Hub tokens                    | `dckr_pat_`                                                                         | image builds                                | Prefix  |
| 9  | GitLab tokens other than personal    | `glptt-` (pipeline trigger), `glrt-` (runner), `gldt-` (deploy), `glcbt-` (CI job)  | CI scripts                                  | Prefix  |
| 10 | Bitbucket app passwords              | `ATBB`                                                                              | Atlassian users                             | Prefix  |
| 11 | HashiCorp Vault tokens               | `hvs.`, `hvb.`                                                                      | a Vault token opens every secret it may read | Prefix |
| 12 | Terraform Cloud and HCP tokens       | `<14 characters>.atlasv1.<60 or more characters>`                                   | infrastructure as code                      | Prefix  |
| 13 | Postman API keys                     | `PMAK-`                                                                             | Postman collections and its MCP server      | Prefix  |
| 14 | Grafana tokens                       | `glsa_` (service account), `glc_` (cloud)                                           | dashboards and alerting                     | Prefix  |
| 15 | Sentry tokens                        | `sntrys_`, `sntryu_`                                                                | error tracking                              | Prefix  |

**D. AI services** (agent tools and MCP servers often carry these)

| #  | What                          | How it is recognised      | Why it matters here                  | Kind   |
|----|-------------------------------|---------------------------|--------------------------------------|--------|
| 16 | Groq                          | `gsk_`                    | model APIs used by agents            | Prefix |
| 17 | Perplexity                    | `pplx-`                   | search and answer APIs               | Prefix |
| 18 | Replicate                     | `r8_`                     | model hosting                        | Prefix |
| 19 | Tavily                        | `tvly-`                   | web search for agents and MCP servers | Prefix |
| 20 | LangSmith / LangChain         | `lsv2_pt_`, `lsv2_sk_`    | agent tracing                        | Prefix |

**E. Cloud and messaging**

| #  | What                          | How it is recognised                                                                | Why it matters here                                  | Kind    |
|----|-------------------------------|-------------------------------------------------------------------------------------|------------------------------------------------------|---------|
| 21 | DigitalOcean tokens           | `dop_v1_`, `doo_v1_`, `dor_v1_`                                                     | cloud accounts                                       | Prefix  |
| 22 | Discord webhook addresses     | `discord.com/api/webhooks/<id>/<token>`                                             | notification scripts                                 | Prefix  |

**F. More services with a fixed prefix**

| #  | What                          | How it is recognised                                           | Why it matters here                         | Kind   |
|----|-------------------------------|----------------------------------------------------------------|---------------------------------------------|--------|
| 23 | Linear API keys               | `lin_api_`                                                     | issue tracking and its MCP server           | Prefix |
| 24 | Notion integration tokens     | `ntn_`; older tokens `secret_` + 43 characters                 | wikis and docs reached through MCP servers  | Prefix |
| 25 | Figma tokens                  | `figd_`                                                        | design files and its MCP server             | Prefix |
| 26 | Databricks tokens             | `dapi` + 32 hex characters                                     | data platforms                              | Prefix |
| 27 | Twilio API keys               | `SK` + 32 hex characters                                       | SMS and voice notifications                 | Prefix |

**G. Other credential carriers** (no pattern covers them yet)

| #  | What                                         | How it is recognised                                                                                 | Why it matters here                                                   | Kind    |
|----|----------------------------------------------|------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------|---------|
| 28 | SQL statements that set a password           | `IDENTIFIED BY <pw>` (Oracle), `WITH PASSWORD = '<pw>'` (SQL Server), `PASSWORD '<pw>'` (PostgreSQL) in `.sql` scripts | database passwords are the most common hard-coded credential | Context |
| 29 | Azure Pipelines variables on two lines       | `- name: dbPassword` followed by `value: <literal>`; today's rule needs name and value on one line    | Azure Pipelines                                          | Context |
| 30 | LDAP bind credentials                        | `java.naming.security.credentials=` and other keys ending in `credentials`                           | LDAP and Active Directory logins                                      | Context |
| 31 | PowerShell plain-text secure strings         | `ConvertTo-SecureString "<literal>" -AsPlainText`                                                    | deployment scripts for Windows servers                                | Context |
| 32 | Windows command-line logins                  | `net use ... /user:<user> <password>`, `cmdkey /pass:<password>`                                     | file shares and scheduled jobs                                        | Context |
| 33 | curl and wget logins                         | `curl -u user:token`, `wget --password=<value>`                                                      | REST calls to Azure DevOps and Jira; SFTP or FTP          | Context |
| 34 | Kubernetes Secret manifests                  | `kind: Secret` with literal `data:` or `stringData:` values                                          | Kubernetes, Helm                                    | Context |
| 35 | Archive passwords in commands                | `7z ... -p<password>`, `zip -P <password>`                                                           | export and archive jobs                                               | Context |
| 37 | More credential file names                   | Oracle wallets (`cwallet.sso`), gcloud stores (`credentials.db`, `access_tokens.db`), Terraform state (`*.tfstate`), KeePass (`*.kdbx`) | Oracle; gcloud logins                     | Context |

**H. Methods beyond single patterns**

| #  | What                                     | How it is recognised                                                                                         | Why it matters here                                                  | Kind    |
|----|------------------------------------------|--------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|---------|
| 38 | Kubeconfig credentials                   | `client-key-data:` and `token:` under `users:`                                                               | cluster access                                                       | Context |
| 39 | Known default passwords in use           | `changeit` (Java keystores), `admin`/`admin`, an empty `sa` password, next to a password key                 | WildFly; defaults are the first thing an attacker tries | Context |
| 40 | Randomness check                         | long random-looking strings under any name, measured by entropy, as gitleaks and TruffleHog do              | catches formats no list has; needs tuning so hashes and IDs don't raise alarms | Method |

### How to add a format

1. Add the pattern to `KNOWN_SECRETS` in `security.py`. A context pattern needs its own check next to the
   assigned-value rule. When a part of the match can be a placeholder, capture that part as group 1: the script
   skips placeholders and `${...}` references there.
2. Add a fake value, built at runtime so the script holds no literal token, to the test harness. Then check two
   things: the finding appears, and the value doesn't appear anywhere in the output.
3. Run the check read-only on your own machine and look at every new finding for false alarms.
4. Move the row from "40 to add later" to "Known formats today", and update the list in
   [CURRENT_SKILL.md](CURRENT_SKILL.md#security-check).

## Sources

- OWASP Top 10 for LLM Applications: https://genai.owasp.org/llm-top-10/
- OWASP Top 10 for Agentic Applications 2026: https://genai.owasp.org/top-10-for-agentic-applications-2026/
- OWASP MCP Top 10 (2025 edition, beta): https://owasp.org/www-project-mcp-top-10/
- OWASP MCP Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html
- MCP security best practices: https://modelcontextprotocol.io/specification/2025-11-25/basic/security_best_practices
- Meta, Agents Rule of Two: https://ai.meta.com/blog/practical-ai-agent-security/
- Simon Willison on the Rule of Two and the lethal trifecta: https://simonwillison.net/2025/Nov/2/new-prompt-injection-papers/
- CWE (MITRE): https://cwe.mitre.org/
- Claude Code security, permissions and MCP: https://code.claude.com/docs/en/security,
  https://code.claude.com/docs/en/permissions, https://code.claude.com/docs/en/mcp
- gitleaks, an open-source secret scanner whose rule set lists many token formats: https://github.com/gitleaks/gitleaks
