# Gmail job-reply agent

A small Python agent that watches a Gmail label for recruiter emails, decides with a **local LLM** whether each one is a job description, and replies (or drafts a reply) with your resume attached.

The classifier runs on [Ollama](https://ollama.com) with Mistral on your own machine, so email content never goes to a cloud LLM.

> **Warning: this agent can send email from your Gmail account.** Start in `mode: draft`, review the drafts it creates, and switch to `mode: send` only when you trust it.

## How it works

1. Every `poll_interval_seconds`, it fetches up to 20 messages that have your source label (for example `Job`) and do not yet have the `job-agent/processed` label.
2. It sends the subject and the first 4,000 characters of the body to the local model, which answers `YES` or `NO`: is this a job opening?
3. If it is, `reply_builder.py` builds a reply from fixed rules. It asks for the job ID if the email has none, and asks for the pay range if the email has no numeric range.
4. It attaches your resume and either sends the reply or saves it as a draft, depending on `mode`.
5. It labels the message `job-agent/processed` so it is never handled twice.

Emails that are not job descriptions are left alone for you to read.

| File | What it does |
|---|---|
| `agent.py` | Main loop. Run it once or as a polling service |
| `classifier.py` | Asks the local model whether an email is a job description |
| `reply_builder.py` | Builds the reply text from rules, with no LLM involved |
| `gmail_client.py` | Gmail API: read, label, send, create drafts |
| `setup_auth.py` | One-time Google sign-in |
| `config.example.yaml` | Settings template |
| `com.example.gmail-job-agent.plist` | Optional macOS launchd service |

## Requirements

- Python 3.10 or newer
- A Gmail account and a Google Cloud project with the Gmail API enabled
- [Ollama](https://ollama.com) with the `mistral` model
- Your resume as a PDF

## Setup

**1. Get the code and install dependencies**

```bash
git clone https://github.com/guyklages/gmail-job-agent.git
cd gmail-job-agent
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**2. Start Ollama and download the model**

```bash
brew install ollama
ollama pull mistral
ollama serve
```

**3. Create Google OAuth credentials**

1. Open the [Google Cloud Console](https://console.cloud.google.com/) and create a project.
2. Enable the **Gmail API**.
3. Configure the OAuth consent screen, and add your own Gmail address as a test user.
4. Create **OAuth client ID** credentials of type **Desktop app**.
5. Download the JSON file and save it in this folder as `credentials.json`.

**4. Sign in once**

```bash
python setup_auth.py
```

A browser window opens. Approve access, and a `token.json` file is saved. The agent asks for permission to read mail, modify labels, and send mail.

**5. Configure**

```bash
cp config.example.yaml config.yaml
```

Edit `config.yaml`:

| Setting | Meaning |
|---|---|
| `gmail.account` | Your Gmail address. The agent warns if you signed in as a different account |
| `gmail.source_label` | The label that holds the emails to check. Create it in Gmail and apply it with a filter |
| `gmail.processed_label` | Label added after handling. Created automatically |
| `resume.path` | Path to your resume PDF |
| `ollama.model` | Local model name, `mistral` by default |
| `mode` | `draft` creates drafts. `send` sends immediately. **Set `draft` first** |
| `poll_interval_seconds` | Seconds between checks |
| `reply.*` | Details used in the reply text |

**6. Run it**

Process the label once and exit:

```bash
python agent.py --once --verbose
```

Run continuously:

```bash
python agent.py
```

## Make the reply your own

The reply text lives in the `reply:` section of `config.yaml`, not in the code:

| Setting | Used when |
|---|---|
| `greeting` | Always. First line of the reply |
| `job_id_request` | The email has no job ID |
| `pay_range_request` | The email has no numeric pay range |
| `closing` | Always. May use `{legal_name}` and `{birth_month_day}` |

`config.example.yaml` contains the author's own wording (California pay-range law, interview status, vacation plans). **Edit every sentence so it is true for you.** Any line you leave out falls back to a neutral default, and setting a line to `""` drops that paragraph.

## Run it in the background on macOS

`com.example.gmail-job-agent.plist` is a launchd template. Replace `YOUR_USERNAME` and the folder paths, and rename the label. Then install it:

```bash
cp com.example.gmail-job-agent.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.example.gmail-job-agent.plist
```

Logs go to `agent.log` in the project folder.

## Safety and privacy

- `credentials.json`, `token.json`, and `config.yaml` hold secrets and personal details. They are listed in `.gitignore`, so keep them out of Git.
- The classifier runs locally, but the Gmail API still sees your mail. The Google token can read, label, and send mail, so protect that file.
- The classifier is a language model and can be wrong. A non-job email might get a reply, and a job email might be skipped. Review drafts before switching to `send`.
- The agent skips mail you sent yourself.

## Limitations

- Classification is a single YES or NO from a small local model with no confidence score.
- The reply is built from fixed rules, not generated, so it is predictable but not tailored to each posting.
- The pay-range check uses regular expressions and can miss unusual formats.
- It handles at most 20 new messages per check.

## Blog post

The design and a step-by-step build are described in the author's blog post:
[Gmail agent for job auto-replies](https://guyklages.com/blog/gmail-agent-for-job-auto-replies)

## License

[MIT](LICENSE)
