# shipslog — GCP OAuth Setup

Step-by-step guide to get your Google Docs integration working.

## Prerequisites

- A Google account
- Python 3.8+
- `pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client`

## 1. Create a GCP Project

1. Go to [console.cloud.google.com](https://console.cloud.google.com)
2. Click **Select a project** → **New Project**
3. Name it anything (e.g., "shipslog") and click **Create**
4. Make sure your new project is selected in the dropdown

## 2. Enable the APIs

In your GCP project:

1. Go to **APIs & Services** → **Library**
2. Search for **Google Docs API** → click it → **Enable**
3. Search for **Google Drive API** → click it → **Enable**

Both APIs are required: Docs for reading/writing document content, Drive for creating new documents.

## 3. Create OAuth 2.0 Credentials

1. Go to **APIs & Services** → **Credentials**
2. Click **+ Create Credentials** → **OAuth client ID**
3. If prompted to configure the consent screen:
   - Choose **External** (works for personal use)
   - Fill in App name (e.g., "shipslog"), your email for support and developer contact
   - Click **Save and Continue** through the remaining screens
   - Under **Test users**, add your Google account email
4. Back in Create credentials → OAuth client ID:
   - Application type: **Desktop app**
   - Name: "shipslog" (or anything)
   - Click **Create**
5. Click **Download JSON** on the confirmation screen
6. Save the downloaded file as `credentials.json` somewhere accessible

## 4. Configure shipslog

Edit `config.json` (copy from `config.example.json` if you haven't already):

```json
{
  "project_roots": ["/path/to/your/projects"],
  "credentials_path": "/absolute/path/to/credentials.json",
  "token_path": ".auth/token.json",
  "journal_doc_title": "Dev Journal — Your Name",
  "linkedin_doc_title": "Technical Portfolio — LinkedIn Ready"
}
```

Leave `journal_doc_id` and `linkedin_doc_id` empty for now — `init` will fill them in.

## 5. Initialize Google Docs

Run:

```bash
python gdocs_client.py init
```

This will:
1. Open your browser for the Google OAuth consent flow
2. Ask you to authorize access to Google Docs and Drive (scope: `documents` + `drive.file`)
3. Save your token to `.auth/token.json` (git-ignored, auto-refreshes)
4. Create two Google Docs in your Drive
5. Print their IDs and save them to `config.json`

## 6. Verify

```bash
python gdocs_client.py read-journal
```

Should print the initial boilerplate content of your journal doc.

## OAuth scope notes

shipslog requests two scopes:
- `https://www.googleapis.com/auth/documents` — read and write Google Docs content
- `https://www.googleapis.com/auth/drive.file` — create new files in Drive (narrower than full Drive access)

The token is per-user and stored locally. It auto-refreshes using the refresh token stored in `.auth/token.json`.

## Troubleshooting

**"Access blocked: shipslog has not completed the Google verification process"**
→ Your app is in test mode. Add your Google account as a test user under OAuth consent screen → Test users.

**"No journal doc ID. Run 'init' first."**
→ `config.json` is missing `journal_doc_id`. Run `python gdocs_client.py init`.

**Token expired / auth errors after a long gap**
→ Delete `.auth/token.json` and re-run `init` to re-authenticate.
