# ChatPDF Altare public demo

This deployment runs the Streamlit version on an Altare Sandbox. The
Sandbox has no Docker or systemd, so the app runs in a Python virtual
environment and an Altare schedule restarts it after a Sandbox restart.

## Limits

The limits are layered because no single layer is enough on its own:

| Layer | Default | Purpose |
| --- | ---: | --- |
| Demo password | required | Keeps casual visitors from spending API quota |
| PDF size | 10 MB | Protects memory and disk |
| PDF text pages | 100 | Bounds extraction and embedding work |
| PDF extracted text | 400,000 characters | Bounds chunk count |
| Question length | 500 characters | Bounds prompt size |
| Questions per browser session | 20/day | Soft per-visitor limit |
| Questions for the whole demo | 100/day | Hard application limit, stored on disk |
| Answer length | 800 tokens | Bounds output cost per question |
| Concurrent processing | 1 question | Protects the 1.25 shared CPU cores |
| DeepSeek balance | small prepaid amount | Final hard spending stop |

The session limit is deliberately called soft: opening a new browser
session creates a new session counter. The global daily counter cannot
be reset that way, and the prepaid DeepSeek balance is the final stop.
Use a separate DeepSeek API key for this demo, keep only a small
balance in the account, and do not enable automatic top-up. If the
key leaks, delete that key in the DeepSeek console; the local key used
for development stays unaffected.

All application limits can be changed in `/root/chatpdf.env`:

```bash
CHATPDF_MAX_PDF_MB=10
CHATPDF_MAX_PAGES=100
CHATPDF_MAX_TEXT_CHARS=400000
CHATPDF_MAX_QUESTION_CHARS=500
CHATPDF_SESSION_DAILY_QUESTIONS=20
CHATPDF_GLOBAL_DAILY_QUESTIONS=100
CHATPDF_MAX_OUTPUT_TOKENS=800
```

Restart ChatPDF after changing them.

## Server layout

- Code: `/root/ChatPDF`
- Virtual environment: `/root/ChatPDF/.venv`
- Secrets and limits: `/root/chatpdf.env` (mode `600`, never committed)
- Daily usage counter: `/root/chatpdf-data/usage.json`
- Log: `/root/chatpdf-data/logs/chatpdf.log`
- Start script: `/root/ChatPDF/deploy/altare/start.sh`

`/root/chatpdf.env` contains:

```bash
DEEPSEEK_API_KEY=replace-with-a-separate-demo-key
CHATPDF_DEMO_PASSWORD=replace-with-a-unique-demo-password
CHATPDF_PORT=replace-with-the-altare-extra-port
```

Do not reuse an important password as the demo password: it is meant
to be shared with people who are allowed to try the demo.

## Install

```bash
cd /root
git clone --branch deploy/altare-demo https://github.com/Waylon06/ChatPDF.git
cd /root/ChatPDF
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv/bin/pip install -r deploy/altare/requirements.txt
chmod +x deploy/altare/start.sh
```

Create `/root/chatpdf.env`, set its mode to `600`, then start:

```bash
/root/ChatPDF/deploy/altare/start.sh
curl -I http://127.0.0.1:${CHATPDF_PORT:-8501}/
```

In the Altare console, add one extra port allocation, point an HTTPS
name at that port in the Network section, and set `CHATPDF_PORT` to the
allocated port number. Streamlit must listen on that exact port.

## Auto-recovery

Create an Altare schedule that sends this command to the console shell
every five minutes:

```bash
/root/ChatPDF/deploy/altare/start.sh
```

The script is idempotent: if Streamlit is already running it exits
without starting a second copy. After a Sandbox restart, the demo
returns within one schedule interval, provided `/root/chatpdf.env`
still exists.

## Operate

```bash
# Logs
tail -n 100 /root/chatpdf-data/logs/chatpdf.log

# Today's global usage
cat /root/chatpdf-data/usage.json

# Stop (the five-minute schedule will restart it)
pkill -f "streamlit run app.py"

# Update code, then restart
cd /root/ChatPDF && git pull
pkill -f "streamlit run app.py" || true
/root/ChatPDF/deploy/altare/start.sh
```

To stop the demo permanently, disable the Altare schedule first, then
stop the Streamlit process and delete the demo DeepSeek API key.
