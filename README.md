# AI Inbox Assistant for Sales Inquiries

This application reads email messages, classifies them, extracts sales lead details, records leads in an Excel workbook, creates reply drafts, and writes a daily summary. It includes 18 fictional sample emails so you can run the whole application locally without an email account or AI API key.

**Email is never sent by this application.** Approving a reply changes its status only; a person would have to send it separately from an email client.

## Contents

- [Requirements](#requirements)
- [Install and run locally](#install-and-run-locally)
- [Run the command line app](#run-the-command-line-app)
- [Use the local review screen](#use-the-local-review-screen)
- [Run the tests](#run-the-tests)
- [Optional: configure an AI model](#optional-configure-an-ai-model)
- [Optional: read from a test mailbox](#optional-read-from-a-test-mailbox)
- [Configuration reference](#configuration-reference)
- [Troubleshooting](#troubleshooting)
- [Project layout and outputs](#project-layout-and-outputs)

## Requirements

- Python 3.10 or newer
- `pip` (included with most Python installations)
- A terminal: PowerShell on Windows, or Terminal on macOS/Linux

The sample-data workflow works offline after the Python packages are installed. An AI provider and a mailbox are optional.

## Install and run locally

Open a terminal in the project directory (the directory containing `main.py` and this README). Create and activate a virtual environment, then install the dependencies.

### Windows PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

If PowerShell blocks activation scripts, you can use the environment's Python directly for each command instead: `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`, then replace `python` below with `.\.venv\Scripts\python.exe`. You can also activate the environment from Command Prompt with `.venv\Scripts\activate.bat`.

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
cp .env.example .env
```

The provided `.env.example` selects the included sample email folder and leaves AI credentials as placeholders. No edits are needed for the first offline run. Keep `.env` private; it is ignored by Git.

## Run the command line app

Run these from the project directory with the virtual environment active. If you skipped activation, use the full environment Python path shown above.

```bash
python main.py run
```

The first run processes the 18 sample messages in `data/sample_emails/`. It prints each message's classification, priority, confidence, review flag, and action. It also creates `output/crm.xlsx`, reply draft files in `output/drafts/`, and a daily summary when you run the summary command:

```bash
python main.py summary
python main.py drafts
```

Other available commands:

```bash
python main.py approve D0001   # mark a draft approved; this does not send it
python main.py reset           # remove generated output/ data and start the demo fresh
```

Running `run` again skips messages already recorded by Message-ID. Use `reset` when you want to replay all sample messages. It removes the generated `output/` directory, so save anything in there that you want to keep before resetting.

## Use the local review screen

With the virtual environment active, start Streamlit from the project directory:

```bash
streamlit run ui.py
```

Streamlit prints a local URL (usually `http://localhost:8501`) and may open it in your browser. The first time, click **Process new emails** in the sidebar. The screen provides:

- **Inbox:** processed emails and category filters.
- **Leads:** searchable lead records and an Excel download.
- **Draft approvals:** the original message beside an editable reply; save, approve, or reject it.
- **Needs review:** correct a classification that was flagged for human review.
- **Daily summary:** current lead, pending reply, and review information.

Stop the local server with `Ctrl+C` in the terminal. Draft approval is a record-keeping action only; the app has no send-email capability.

## Run the tests

The tests use Python's built-in `unittest` framework and force offline rules mode. They verify sample classifications, duplicate handling, safe repeat runs, draft editing, review corrections, and the absence of email sending code.

```bash
python -m unittest discover -s tests -v
```

The tests use temporary files for their workbook and drafts, so they do not require an AI API key or a live mailbox.

## Optional: configure an AI model

Without a configured endpoint, the app uses its built-in keyword and pattern rules. To use an OpenAI-compatible API, edit `.env` and set all three values below to the credentials and model supported by your provider:

```dotenv
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=your-provider-model-name
LLM_API_KEY=your-secret-api-key
```

The example provider settings in `.env.example` also include Gemini and local Ollama. Uncomment and configure only one provider's base URL and model. For Ollama, start Ollama and pull the selected model first; use `LLM_API_KEY=ollama` if your local endpoint expects a key. Provider model names and free-tier availability can change, so check the provider's current documentation if a request fails.

The application sends the email subject and up to the first 4,000 characters of the body to the configured model endpoint. Keep API keys out of source control. If the AI request fails, processing falls back to offline rules. Restart the command or Streamlit process after changing `.env` so settings are reloaded.

## Optional: read from a test mailbox

The default `MAIL_SOURCE=folder` reads the supplied `.eml` files. To read unread messages from IMAP instead, use a mailbox created specifically for testing, configure its IMAP access, and change `.env`:

```dotenv
MAIL_SOURCE=imap
IMAP_HOST=imap.gmail.com
IMAP_USER=your-test-mailbox@example.com
IMAP_PASSWORD=your-test-mailbox-app-password
```

For Gmail, use an app password if your account setup supports it; do not put your regular password in the file. Provider settings differ for Outlook and other mail services. The app connects over SSL and selects the inbox read-only, fetching unseen messages with `BODY.PEEK` so it does not mark them read. It does not send messages. Treat mailbox contents as data that may be sent to your configured AI endpoint when AI mode is enabled. Switch back to `MAIL_SOURCE=folder` to return to the sample data workflow.

## Configuration reference

All settings are read from `.env` in the project directory. Blank or omitted optional values use the defaults shown.

| Variable | Purpose | Default / example |
|---|---|---|
| `MAIL_SOURCE` | `folder` for `.eml` files or `imap` for unseen test mailbox messages | `folder` |
| `EMAIL_FOLDER` | Folder read when `MAIL_SOURCE=folder` | `data/sample_emails` |
| `LLM_BASE_URL` | OpenAI-compatible API base URL | blank (offline rules) |
| `LLM_MODEL` | Model name accepted by the endpoint | blank (offline rules) |
| `LLM_API_KEY` | Endpoint API key | blank (offline rules) |
| `IMAP_HOST` | IMAP server hostname | `imap.gmail.com` |
| `IMAP_USER` | Test mailbox username/address | blank |
| `IMAP_PASSWORD` | Test mailbox app password | blank |
| `COMPANY_NAME` | Company name used in model instructions | `Eminenture` |
| `SENDER_NAME` | Name used to sign generated reply drafts | `Eminenture Sales Team` |
| `CONFIDENCE_THRESHOLD` | Below this classification confidence, flag an email for review | `0.70` |

## Troubleshooting

- **`python` or `py` is not found:** install Python 3.10+ and enable the option to add Python to PATH, then reopen the terminal. On macOS/Linux, use `python3` to create the environment.
- **`Activate.ps1` is blocked:** use `.\.venv\Scripts\python.exe` for commands, or activate from Command Prompt with `.venv\Scripts\activate.bat`.
- **`No module named ...`:** confirm the virtual environment is active and run `python -m pip install -r requirements.txt` again.
- **No new emails processed:** the sample messages have already been recorded. Run `python main.py reset`, then `python main.py run` to replay them.
- **AI classification is not being used:** confirm `LLM_BASE_URL`, `LLM_MODEL`, and `LLM_API_KEY` are all set, then restart the process. With any value missing, offline rules mode is used.
- **AI endpoint errors:** verify the base URL, model name, and key with the provider. The app retries requests and then falls back to rules.
- **IMAP login errors:** confirm IMAP is enabled, the host and username are right, and the test account's app password is current. The configured mailbox must be reachable from your network.
- **Port 8501 is busy:** start Streamlit with another port, for example `streamlit run ui.py --server.port 8502`.

## Project layout and outputs

```text
app/                 Mail reading, classification, CRM, drafts, and summary modules
data/sample_emails/  18 fictional .eml messages for local demos
tests/               Offline unit tests
output/              Generated workbook, draft files, and daily summaries (created at runtime)
sample_output/       Example output files
main.py              Command-line entry point
ui.py                Streamlit review screen
.env.example         Starting configuration template
requirements.txt     Python dependencies
```

The Excel workbook has **Leads**, **Emails**, and **Drafts** sheets. Only new inquiries and quote requests create leads; eligible business inquiries and client follow-ups can get reply drafts. Duplicate senders are deduplicated. Classification rules and the six service lines are defined in `app/`.
