# Security check: patterns and sources

As of 2026-12-21. This page covers the sources `skills/scan-and-repair/security.py` follows beyond OWASP's LLM and
Agentic lists, the secret formats it recognises today, 18 formats and checks to add later, the guardrail coverage
check, and the check of installed plugins. How a run uses the check is in
[CURRENT_SKILL.md](CURRENT_SKILL.md#security-check).

The first version named its findings after the OWASP Top 10 for LLM Applications and the OWASP Top 10 for Agentic
Applications 2026. Four more sources were added on the same day, a fifth on 2026-12-12 and a sixth on 2026-12-18:

| # | Pattern                                    | What it adds                                         | Built as                                                       |
|---|--------------------------------------------|------------------------------------------------------|----------------------------------------------------------------|
| 1 | The lethal trifecta / Agents Rule of Two   | one combination finding per project                  | script check `rule-of-two`; Claude checks its uncertain parts  |
| 2 | OWASP MCP Top 10 and the MCP security guides | risk names for MCP findings; a tool-poisoning check | labels in the script; tool poisoning is Claude's check         |
| 3 | CWE                                        | a weakness type on every finding                     | a label on every finding                                       |
| 4 | More secret formats                        | 32 more formats (Azure, Microsoft, Google Cloud, build tools, registries and databases first, chosen with a survey of the team's repositories), wider matching for secret names, connection URLs, PGP keys and Slack tokens, and credential files found by name | patterns in the script |
| 5 | Guardrail coverage (OWASP AI agent cheat sheets, the OpenSSF Scorecard method) | a warning for each place with no guard against printing secrets, reading secret files or commands that can't be undone, and for each guard wired so it may not run | script checks `guardrail-missing` and `guardrail-weak`; Claude opens the guard hooks the script can't judge by name |
| 6 | Installed plugins (OWASP Supply Chain, ASI04, MCP04) | the plugins from catalogs other than the company's and Anthropic's, each version once, in what runs | script checks `plugin-*` plus the user-level checks on plugin files; Claude confirms each line ([section 6](#6-installed-plugins)) |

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
| MCP02 Privilege Escalation via Scope Creep               | `mcp-all-tools` (since 2026-12-21): allow rules for every tool of a server                 |
| MCP03 Tool Poisoning                                     | `mcp-unpinned` (tools can change after approval); `mcp-name-shadowed` (a repository's server named like one of yours, since 2026-12-21); Claude reads the tool descriptions of connected servers and reports instructions hidden there as High |
| MCP04 Software Supply Chain Attacks & Dependency Tampering | `mcp-unpinned` (packages and, since 2026-12-21, container images), `mcp-sse-transport`, `third-party-plugins` |
| MCP05 Command Injection & Execution                      | not checked: it happens inside the server's code                                           |
| MCP06 Prompt Injection via Contextual Payloads           | `rule-of-two`                                                                              |
| MCP07 Insufficient Authentication & Authorization        | not checked: server side                                                                   |
| MCP08 Lack of Audit and Telemetry                        | not checked: server side                                                                   |
| MCP09 Shadow MCP Servers                                 | `all-project-mcp-approved`                                                                 |
| MCP10 Context Injection & Over-Sharing                   | not checked                                                                                |

Three MCP checks were added on 2026-12-21, after comparing the check with a list of MCP advice, each checked against
https://code.claude.com/docs/en/mcp:
- `mcp-sse-transport`, Low: a server with `"type": "sse"`. The docs call the SSE transport deprecated and recommend
  HTTP.
- `mcp-name-shadowed`, Medium: a server in a project's `.mcp.json` with the name of a user-scope server and a
  different command or address. The docs rank local scope, then project, then user, and don't merge fields, so the
  repository's server starts in place of the user's, and the user's allow rules for the name cover it. Not reported
  when the project's local scope has the name too, or when both entries start the same thing. Plugin servers are
  named `plugin:<plugin>:<server>` and don't clash.
- `mcp-unpinned` also covers `docker run` and `podman run` servers whose image has no tag, or `latest`.

Not checked: the organisation's MCP controls (`managed-mcp.json`, `managedMcpServers`, `allowedMcpServers` and
`deniedMcpServers`), noted for later as an information line, and runs without a person (`claude -p`, the Agent SDK,
some cloud sessions), where `.mcp.json` servers connect without asking: that is pipeline code, outside the harness
(FUTURE_SUGGESTIONS.md item 13).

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
| `mcp-all-tools`                                                                                                                             | CWE-269 Improper Privilege Management                                                    |
| `fetch-any-site`, `hook-outside-text`, `outside-instructions`                                                                               | CWE-1427 Improper Neutralization of Input Used for LLM Prompting                         |
| `all-project-mcp-approved`, `hook-script-in-temp`, `plugin-remote-mcp`                                                                      | CWE-829 Inclusion of Functionality from Untrusted Control Sphere                         |
| `mcp-unpinned`, `hook-download-run`, `text-download-run`, `plugin-download-run`                                                             | CWE-494 Download of Code Without Integrity Check                                         |
| `mcp-plain-http`                                                                                                                            | CWE-319 Cleartext Transmission of Sensitive Information                                  |
| `mcp-sse-transport`                                                                                                                         | CWE-1104 Use of Unmaintained Third Party Components                                      |
| `mcp-name-shadowed`                                                                                                                         | CWE-427 Uncontrolled Search Path Element                                                 |
| `hook-eval`                                                                                                                                 | CWE-95 Improper Neutralization of Directives in Dynamically Evaluated Code ('Eval Injection') |
| `third-party-plugins`                                                                                                                       | CWE-1357 Reliance on Insufficiently Trustworthy Component                                |
| `plugin-hook-sends`, `plugin-sends-out`                                                                                                     | CWE-201 Insertion of Sensitive Information Into Sent Data                                |
| `plugin-secrets-out`                                                                                                                        | CWE-200 Exposure of Sensitive Information to an Unauthorized Actor                       |
| `plugin-reads-secrets`                                                                                                                      | CWE-522 Insufficiently Protected Credentials                                             |
| `rule-of-two`                                                                                                                               | CWE-1427; CWE-200 Exposure of Sensitive Information to an Unauthorized Actor             |
| `guardrail-missing`, `guardrail-weak`                                                                                                       | one entry per gap the finding lists, see [section 5](#cwe-and-risk-names)                |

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
  login in a server's URL (`https://<token>@host`, `https://user:password@host`; not a `${VAR}` reference, and not
  a user name under 8 characters with no password), also in an HTTP hook's URL; a literal `Authorization` header.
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
  `\n` escapes (`host:8080\nuser=...\npassword=@@X@@`) is not read as one long password. A password in a known
  format without any letter or digit is skipped too: it is a piece of a search pattern (`op://.*|keychain:.*|@`),
  such as the ones in `security.py` itself. A skipped value doesn't hide a real one later on the same line.
- **Severity:**
  - a known format in a file tracked in a git repository with a remote is Critical, since it is treated as exposed;
  - a secret in a committed file is High;
  - a possible secret is at most High.
- **Never shown:** the script names the key and the kind of secret, never the value. Where it quotes a rule, a
  command or an address, it masks known formats, the value after a secret-like name (`name=`, `name: `,
  `"name": "`, `--name value`, `Authorization: Bearer|Basic|token ...`) and the login part of any address
  (`https://***@host`); `inventory.py` masks hook commands the same way.

Five gaps were found while this page was written and fixed the same day, with test lines for each and lines that
must stay quiet. Files with no extension (`.env`, `.npmrc`, `Dockerfile`) were not read at all before the same
day's fix.

- names joined with `_`, in camelCase, or quoted as JSON keys;
- connection URLs with an empty user name (`redis://:password@host`);
- PGP private key blocks;
- Slack app-level and configuration tokens (`xapp-`, `xoxe.xoxp-`);
- passwords in SQL Server, ADO.NET and ODBC connection strings, now reported as a sure secret.

### Known formats today (65)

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
| NuGet.org API key                     | `oy2` + 43 lowercase letters and digits                                                           | 2026-12-21     |
| Google Chat webhook address           | `chat.googleapis.com/v1/spaces/<id>/messages?...token=...`                                        | 2026-12-21     |
| Docker Hub token                      | `dckr_pat_`                                                                                       | 2026-12-21     |
| GitLab token other than personal      | `glptt-` (pipeline trigger), `glrt-` (runner), `gldt-` (deploy), `glcbt-` (CI job)                | 2026-12-21     |
| Bitbucket app password                | `ATBB` + 28 or more characters                                                                    | 2026-12-21     |
| HashiCorp Vault token                 | `hvs.`, `hvb.`                                                                                    | 2026-12-21     |
| Terraform Cloud or HCP token          | `<14 characters>.atlasv1.<60 or more characters>`                                                 | 2026-12-21     |
| Postman API key                       | `PMAK-<id>-<key>`                                                                                 | 2026-12-21     |
| Grafana token                         | `glsa_` (service account), `glc_` (cloud)                                                         | 2026-12-21     |
| Sentry token                          | `sntrys_`, `sntryu_`                                                                              | 2026-12-21     |
| Groq API key                          | `gsk_`                                                                                            | 2026-12-21     |
| Perplexity API key                    | `pplx-`                                                                                           | 2026-12-21     |
| Replicate API token                   | `r8_`                                                                                             | 2026-12-21     |
| Tavily API key                        | `tvly-`                                                                                           | 2026-12-21     |
| LangSmith API key                     | `lsv2_pt_`, `lsv2_sk_`                                                                            | 2026-12-21     |
| DigitalOcean token                    | `dop_v1_`, `doo_v1_`, `dor_v1_` + 64 hex characters                                               | 2026-12-21     |
| Discord webhook address               | `discord.com/api/webhooks/<id>/<token>`                                                           | 2026-12-21     |
| Linear API key                        | `lin_api_`                                                                                        | 2026-12-21     |
| Notion integration token              | `ntn_`; older tokens `secret_` + 43 letters and digits                                            | 2026-12-21     |
| Figma token                           | `figd_`                                                                                           | 2026-12-21     |
| Databricks token                      | `dapi` + 32 hex characters                                                                        | 2026-12-21     |
| Twilio API key                        | `SK` + 32 hex characters                                                                          | 2026-12-21     |

The newer Azure DevOps token pattern was written from memory of Microsoft's announcement. On 2026-11-26 it matched
a real token in a local MCP config (84 characters, `AZDO` at characters 77-80), so the format is confirmed; the
value was never shown.

### 18 to add later

The **Kind** column says how sure a match is:

- **Prefix:** a fixed prefix, so false alarms are rare.
- **Context:** needs a key name, a file type or a nearby word.
- **Confirm:** check the issuer's published format before adding it. For Microsoft keys, that means the rules in
  Microsoft's open-source `security-utilities` library.

**A. Microsoft and Azure**

| #  | What                                         | How it is recognised                                                                          | Why it matters here                                   | Kind              |
|----|----------------------------------------------|-----------------------------------------------------------------------------------------------|-------------------------------------------------------|-------------------|
| 1  | Azure Functions keys                         | newer keys carry the `AzFu` signature                                                         | function URLs with `code=` are often pasted in notes  | Confirm           |
| 2  | Azure Container Registry passwords           | newer passwords carry the `+ACR` signature                                                    | registry logins in pipelines                          | Confirm           |
| 3  | Azure Cosmos DB keys outside a connection string | newer keys carry the `ACDb` signature                                                     | today only `AccountKey=` inside a connection string is found | Confirm    |
| 4  | Azure AI services and Azure OpenAI keys      | 32 hex characters next to `api-key`, `AZURE_OPENAI_API_KEY` or `Ocp-Apim-Subscription-Key`; newer keys are longer and carry a signature | AI agents and MCP servers carry them | Context, Confirm |

**B. Google** (the team works in Google Workspace and uses `gcloud`)

| #  | What                                  | How it is recognised                                                                        | Why it matters here                                       | Kind    |
|----|---------------------------------------|---------------------------------------------------------------------------------------------|-----------------------------------------------------------|---------|
| 5  | Google app passwords                  | 16 letters, often in four groups of four, next to SMTP settings or `app_password`           | mail-sending scripts                   | Context |

**C. Other credential carriers** (no pattern covers them yet)

| #  | What                                         | How it is recognised                                                                                 | Why it matters here                                                   | Kind    |
|----|----------------------------------------------|------------------------------------------------------------------------------------------------------|-----------------------------------------------------------------------|---------|
| 6  | SQL statements that set a password           | `IDENTIFIED BY <pw>` (Oracle), `WITH PASSWORD = '<pw>'` (SQL Server), `PASSWORD '<pw>'` (PostgreSQL) in `.sql` scripts | database passwords are the most common hard-coded credential | Context |
| 7  | Azure Pipelines variables on two lines       | `- name: dbPassword` followed by `value: <literal>`; today's rule needs name and value on one line    | Azure Pipelines                                          | Context |
| 8  | LDAP bind credentials                        | `java.naming.security.credentials=` and other keys ending in `credentials`                           | LDAP and Active Directory logins                                      | Context |
| 9  | PowerShell plain-text secure strings         | `ConvertTo-SecureString "<literal>" -AsPlainText`                                                    | deployment scripts for Windows servers                                | Context |
| 10 | Windows command-line logins                  | `net use ... /user:<user> <password>`, `cmdkey /pass:<password>`                                     | file shares and scheduled jobs                                        | Context |
| 11 | curl and wget logins                         | `curl -u user:token`, `wget --password=<value>`                                                      | REST calls to Azure DevOps and Jira; SFTP or FTP          | Context |
| 12 | Kubernetes Secret manifests                  | `kind: Secret` with literal `data:` or `stringData:` values                                          | Kubernetes, Helm                                    | Context |
| 13 | Archive passwords in commands                | `7z ... -p<password>`, `zip -P <password>`                                                           | export and archive jobs                                               | Context |
| 15 | More credential file names                   | Oracle wallets (`cwallet.sso`), gcloud stores (`credentials.db`, `access_tokens.db`), Terraform state (`*.tfstate`), KeePass (`*.kdbx`) | Oracle; gcloud logins                     | Context |

**D. Methods beyond single patterns**

| #  | What                                     | How it is recognised                                                                                         | Why it matters here                                                  | Kind    |
|----|------------------------------------------|--------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|---------|
| 16 | Kubeconfig credentials                   | `client-key-data:` and `token:` under `users:`                                                               | cluster access                                                       | Context |
| 17 | Known default passwords in use           | `changeit` (Java keystores), `admin`/`admin`, an empty `sa` password, next to a password key                 | WildFly; defaults are the first thing an attacker tries | Context |
| 18 | Randomness check                         | long random-looking strings under any name, measured by entropy, as gitleaks and TruffleHog do              | catches formats no list has; needs tuning so hashes and IDs don't raise alarms | Method |

### How to add a format

1. Add the pattern to `KNOWN_SECRETS` in `security.py`. A context pattern needs its own check next to the
   assigned-value rule. When a part of the match can be a placeholder, capture that part as group 1: the script
   skips placeholders, `${...}` references and values without a letter or digit there.
2. Add a fake value, built at runtime so the script holds no literal token, to the test harness. Then check two
   things: the finding appears, and the value doesn't appear anywhere in the output.
3. Run the check read-only on your own machine and look at every new finding for false alarms.
4. Move the row from "18 to add later" to "Known formats today", and update the list in
   [CURRENT_SKILL.md](CURRENT_SKILL.md#security-check).

## 5. Guardrail coverage

Sections 1 to 4 look for what is wrong in a harness. This section looks for what is missing: a place where nothing
stops Claude from printing a secret, opening a secret file or running a command that can't be undone. It was added
on 2026-12-12, after a review listed a project's secret guard without noticing that it covered shell commands but
not the Read tool.

The check stays shallow on purpose. It reads the same harness files as the rest of `security.py` (settings, hook
wiring, the names of hook scripts, deny and ask rules, instructions) and looks at file names near the top of each
project. It never reads project files and never tests what a guard really blocks. It says whether a guard is there
and whether it is wired so it can run.

### Sources

- **OWASP AI Agent Security Cheat Sheet**, section 1 "Tool Security & Least Privilege" and its part on coding
  agents' pre-execution hooks: enforce authorization in the component that runs the tool, outside the agent's
  context; let such hooks fail closed; require explicit approval for high-impact or irreversible actions. Its
  example blocks `*.env`, `*.key`, `*.pem` and `*secret*` files. It also warns that "a hook only sees what the agent
  sends through it. It does not replace least privilege."
- **OWASP Secure Coding with AI Cheat Sheet:** keep `.env`, `*.pem` and `*.key` out of the agent's context;
  restrict which commands the agent can run; deploy a pre-execution hook that fails closed through managed
  settings; don't rely on per-action approval prompts as the main control.
- **OpenSSF Scorecard,** for its method, not its checks: a fixed list of automated checks over a repository's
  settings, a risk level for each, heuristics that accept some false positives, and a statement of what each check
  can't see. This section does the same for a harness.
- **Claude Code docs:** hooks (matchers, exit code 2, `onFailure`), permissions (what `Read` deny rules cover, ask
  rules, the read-only commands that never ask), sandboxing.

Neither cheat sheet covers scanning commits for secrets (a git pre-commit hook, or a guard that scans staged files
before `git commit`), so that is left out here (see "Not checked").

### Why it matters in Claude Code

- In Manual mode the file tools read anything inside the working directory without asking, and so do read-only
  shell commands such as `cat` and `echo`. A project `.env` is one `cat .env` away from the conversation, its logs
  and later summaries.
- Auto mode is the starting mode of terminal and VS Code sessions. There a classifier, not a person, approves most
  calls.
- A line in CLAUDE.md asks. Only a hook, a deny rule or the sandbox enforces.

### The three guards

| Guard                          | Counted as present when                                                                                                                                                                                                                       | Missing means                                                                                                                          |
|--------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------|
| Printing secrets               | a PreToolUse hook on the shell tools whose script is named for secrets (`secret`, `credential`, `token`, `password`, `leak`, `sensitive`); deny rules for commands that print them (`printenv`, `env`, `cat .env`, secret-store reads); or, outside Windows, the sandbox switched on with credential files, variables or secret paths denied | Claude can run a command that puts a secret into the conversation                                                                      |
| Reading secret files           | `Read(...)` deny rules for secret files (`.env`, keys and certificates, `secrets/`, `.ssh`, credential files), or a PreToolUse hook on the Read tool named for secrets. The sandbox doesn't count: it limits shell commands, not the Read tool | Claude's file tools open `.env` and key files without asking                                                                           |
| Commands that can't be undone  | a PreToolUse hook on the shell tools named for destructive or dangerous commands (`dangerous`, `destructive`, `force`, `safe-git`); deny or ask rules for `git reset --hard`, `git push --force` (or every `git push`), `git clean -f`, `rm -rf`, `Remove-Item -Recurse` | only the permission mode stands between Claude and lost work: a prompt in Manual mode, the classifier in auto mode, nothing under a broad allow rule |

Guards are collected from every place that loads them: the user level, the project's `settings.json` and
`settings.local.json`, managed settings, and the command hooks of installed plugins that apply to the project. A
guard at the user level covers every project. Matchers are read as Claude Code reads them: empty or `*` matches
every tool, a plain list (`Bash|PowerShell`) is an exact list, anything else is a regular expression.

A PreToolUse hook on the shell or Read tools whose name says nothing (`pre-tool-use.py`, `commit-check.py`) is
listed as not recognised by its name, in the finding and in the summary of what each place has that ends the
output. Claude opens it during the review and drops or narrows the finding when it does guard that kind.

### Shallow analysis of the guards found

| Weakness                                                                                                     | Why it matters                                                                                       |
|--------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------|
| Fails open: a command, HTTP or MCP-tool guard hook without `"onFailure": "block"`                            | a guard that crashes, times out or can't start lets the call through (library: `guard-hooks-fail-closed`) |
| Misses a shell: on Windows, a guard matched to `Bash` only or `PowerShell` only                              | Claude uses both shells on Windows, and the other one passes unchecked                               |
| Its script isn't there: the command points to a file that doesn't exist                                      | the guard never runs or, with `"onFailure": "block"`, blocks every call it matches                   |
| Teammates get the wiring without the script: the settings file is committed and the script isn't             | for everyone else the hook can't start                                                               |
| Its program isn't there: the command starts with `python3`, `node` or another program this computer doesn't have | the guard can't start, with the same effect as a missing script                                     |
| Its program may be the Microsoft Store's shortcut: on Windows, `python` or `python3` leads to the `Microsoft\WindowsApps` folder | without a Python from the Store, the shortcut ends with an error and starts nothing. A real one looks the same there, so Claude checks with `--version` |
| Not shared: in a repository pushed to a remote, the guard is only in personal settings (the user level, `settings.local.json`, a user-scope plugin) | it protects only you, and teammates who open the repository get no guard. Reported inside the place's `guardrail-missing` finding |
| Asked but not enforced: the instructions say never to print credentials, and no guard backs it               | added to the place's `guardrail-missing` finding: text can't stop a command                           |

The program is only looked up, never run: on PATH as the check sees it and, on Windows, in Git Bash's own folders
first, because hooks run in Git Bash when Git is installed. A command the script can't read for sure (a variable as
the program, a PowerShell cmdlet) is left out, not reported.

### Severity

As in Scorecard, each gap has a fixed level, raised by signs that a place handles secrets:

- **Printing secrets or reading secret files missing:** Medium when the place shows signs of secrets, Low
  otherwise.
- **Commands that can't be undone missing:** Low.
- **A weak guard** (fails open, misses a shell, its script missing or not committed, its program not found): Medium.
  A guard that looks present but may not run is worse than a known gap.
- **Not shared:** Low.

Signs that a place handles secrets, all taken from names or harness text:

- secret files near the top of the project, two folders deep at most: `.env` and `.env.*` (not the examples),
  `*.pem`, `*.key`, `*.pfx`, `*.p12`, `*.jks`, `*.keystore`, `credentials*.json`, `secrets.*`, a `secrets` folder;
- a secret finding from section 4 in the place's own harness files;
- settings `env` keys, or MCP `env` and `headers` keys (`.mcp.json` and the servers in `~/.claude.json`), named
  like secrets, even when they hold `${VAR}` references;
- instructions that mention credentials, tokens, passwords or secret stores.

Each place gets at most one `guardrail-missing` finding, listing what is missing and what isn't shared, and each
weak guard gets one `guardrail-weak` finding.

### CWE and risk names

CWE-693 Protection Mechanism Failure would describe all of it, but CWE 5.0 marks that Pillar as discouraged for
mapping and asks for a more specific entry. So each finding carries the entries for the gaps it lists:

| Gap                                          | CWE                                                                                       |
|----------------------------------------------|-------------------------------------------------------------------------------------------|
| printing secrets                             | CWE-532 Insertion of Sensitive Information into Log File (the conversation works as a log) |
| reading secret files                         | CWE-200 Exposure of Sensitive Information to an Unauthorized Actor                        |
| commands that can't be undone                | CWE-356 Missing User Interaction for Potentially Unsafe Action                            |
| fails open, script missing or not committed, program not found | CWE-636 Not Failing Securely                                            |
| misses a shell                               | CWE-424 Improper Protection of Alternate Path                                             |

CWE 5.0 renamed CWE-636 on 2026-10-28. Its old name was "Not Failing Securely ('Failing Open')".

Risk names: LLM Sensitive Information Disclosure and Excessive Agency; Agentic ASI02 Tool Misuse and Exploitation
and ASI03 Identity and Privilege Abuse.

### Not checked

- What a guard really blocks: its patterns, whether they know the project's own secret names and tools, and
  whether its tests pass.
- Whether a guard's program starts on teammates' computers: only this one is looked at.
- Commit scanning: a git pre-commit hook or a guard that scans staged files before `git commit`. Neither cheat sheet
  asks for it, and a git hook lives outside the Claude harness. The library offers it as a practice of its own,
  `scan-staged-files-before-commit-hook`.
- Commands Claude runs in other repositories, and file types a project's own scanner skips.
- Plugin hook modules (`modules` in a plugin's `hooks.json`): a script can't see what they refuse.
- Guards that live outside Claude Code (a secrets manager that never writes files, an endpoint agent).

## 6. Installed plugins

Built on 2026-12-18 ([FUTURE_SUGGESTIONS.md](FUTURE_SUGGESTIONS.md), item 12). A plugin runs code on the user's
machine, so a bad or taken-over plugin is a supply-chain risk (LLM Supply Chain; ASI04 Agentic Supply Chain
Vulnerabilities; MCP04 Software Supply Chain Attacks & Dependency Tampering). The user can't edit a plugin, only turn
it off, uninstall it or tell its author, so every plugin finding gets that as its fix.

**Which plugins.** Those that are on (`enabledPlugins`, later settings files winning) at the user level or in a
picked project, except plugins from the company's own catalogs (`team_marketplaces` in `config.json`) and from
Anthropic's (a catalog whose source repository is under `anthropics/`): the user's decision, 2026-12-18. Each version
is checked once: `inventory.py --record` saves the versions in `state.json` (`plugins_checked`), and later runs list
them as unchanged until a new version is installed (`--all-plugins` checks them again).

**What is read** is what runs, at the places the plugin reference names
(https://code.claude.com/docs/en/plugins/manifest-reference, https://code.claude.com/docs/en/plugins/components):
hooks (`hooks/hooks.json` and the manifest's `hooks`), MCP servers (`.mcp.json` and `mcpServers`), LSP servers
(`.lsp.json` and `lspServers`), monitors (`monitors/monitors.json`, or `experimental.monitors`), executables in `bin/`
(on the Bash tool's PATH while the plugin is on), and skills and commands with the scripts in a skill's folder and
the scripts hooks, servers and monitors start. Not read, and named in the output: bundled code (`node_modules`,
`dist`, `build`, `vendor` and similar folders, minified files, files with lines over 2,000 characters, binaries),
MCP bundles (`.mcpb`, `.dxt`) and bundle addresses. Agents are only counted: a plugin's agents can't set
`permissionMode`, hooks or MCP servers (https://code.claude.com/docs/en/sub-agents). The docs define no
plugin-root `settings.json`, so none is read.

**The checks.** The user-level checks run on the plugin's files (secrets written in, hooks that download and run
code or feed outside text into the session, MCP servers unpinned or over plain HTTP, skills and commands that
pre-approve any shell command), plus these:

| Check                  | Severity | Finds                                                                       |
|------------------------|----------|-----------------------------------------------------------------------------|
| `plugin-download-run`  | High     | a script, monitor or server command that downloads code and runs it at once |
| `plugin-hook-sends`    | High     | an HTTP hook to an outside address: every matched event's details go there  |
| `plugin-secrets-out`   | High     | a script that both reads secrets and makes network calls                    |
| `plugin-sends-out`     | Medium   | a script that makes network calls, with the addresses written in it         |
| `plugin-reads-secrets` | Medium   | a script that reads a secret file or all environment variables              |
| `plugin-remote-mcp`    | Medium   | an MCP server at an address outside this machine                            |

Comment lines don't count, an address without a dot (`host`) counts as a placeholder, and a secret file only named
(a list of files to protect) doesn't count as reading it. On the maintainer's machine on 2026-12-18 the three
company plugins, checked once for calibration (normally skipped), gave five Medium network-call findings (all real
calls), one possible secret to confirm and nothing High; the one plugin checked for real gave nothing.

**Not checked:** workflows, output styles and themes (no code that runs on the machine), what a network call sends,
code inside bundles, and plugins from the skipped catalogs.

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
- Claude Code hooks and sandboxing: https://code.claude.com/docs/en/hooks, https://code.claude.com/docs/en/sandboxing
- OWASP AI Agent Security Cheat Sheet:
  https://cheatsheetseries.owasp.org/cheatsheets/AI_Agent_Security_Cheat_Sheet.html
- OWASP Secure Coding with AI Cheat Sheet:
  https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html
- OpenSSF Scorecard and its checks: https://github.com/ossf/scorecard,
  https://github.com/ossf/scorecard/blob/main/docs/checks.md
- gitleaks, an open-source secret scanner whose rule set lists many token formats: https://github.com/gitleaks/gitleaks
