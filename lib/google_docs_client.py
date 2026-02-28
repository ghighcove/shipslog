"""
Google Docs API client wrapper.
Handles authentication, token refresh, and document operations.
Follows the same auth pattern as GoogleTasksClient but with Docs/Drive scopes.
"""

import os
import re
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = [
    'https://www.googleapis.com/auth/documents',
    'https://www.googleapis.com/auth/drive.file',
]


class GoogleDocsClient:
    """Thin wrapper around the Google Docs and Drive APIs."""

    def __init__(self, creds_path, token_path):
        self.creds_path = creds_path
        self.token_path = token_path
        self.docs_service = None
        self.drive_service = None

    def authenticate(self):
        """Authenticate and build both services. Returns self for chaining."""
        creds = None

        if os.path.exists(self.token_path):
            creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(self.creds_path, SCOPES)
                creds = flow.run_local_server(port=0, access_type='offline', prompt='consent')

            os.makedirs(os.path.dirname(self.token_path), exist_ok=True)
            with open(self.token_path, 'w') as f:
                f.write(creds.to_json())

        self.docs_service = build('docs', 'v1', credentials=creds)
        self.drive_service = build('drive', 'v3', credentials=creds)
        return self

    def _ensure_service(self):
        if not self.docs_service:
            raise RuntimeError("Not authenticated. Call authenticate() first.")

    def create_doc(self, title):
        """Create a new Google Doc. Returns the document ID."""
        self._ensure_service()
        doc = self.docs_service.documents().create(body={'title': title}).execute()
        return doc['documentId']

    def read_doc(self, doc_id):
        """Read a Google Doc and return its full plain-text content."""
        self._ensure_service()
        doc = self.docs_service.documents().get(documentId=doc_id).execute()
        text = ''
        for element in doc.get('body', {}).get('content', []):
            if 'paragraph' in element:
                for part in element['paragraph'].get('elements', []):
                    if 'textRun' in part:
                        text += part['textRun']['content']
        return text

    def _get_doc_end_index(self, doc_id):
        """Get the end index of the document body."""
        doc = self.docs_service.documents().get(documentId=doc_id).execute()
        body = doc.get('body', {})
        content = body.get('content', [])
        if content:
            last = content[-1]
            return last.get('endIndex', 1)
        return 1

    def prepend_content(self, doc_id, content):
        """Insert content at the beginning of the doc body (index 1, after title)."""
        self._ensure_service()
        # Insert text at position 1 (start of body)
        requests = [
            {
                'insertText': {
                    'location': {'index': 1},
                    'text': content + '\n',
                }
            }
        ]
        self.docs_service.documents().batchUpdate(
            documentId=doc_id,
            body={'requests': requests},
        ).execute()

    def replace_section(self, doc_id, section_marker, content):
        """Replace content between section markers.

        Markers are lines like: <!-- SECTION:marker_name -->
        Content between <!-- SECTION:marker_name --> and <!-- /SECTION:marker_name -->
        gets replaced.

        Returns:
            int: The document index where content was inserted (for applying formatting).
        """
        self._ensure_service()
        doc_text = self.read_doc(doc_id)

        start_marker = f'<!-- SECTION:{section_marker} -->'
        end_marker = f'<!-- /SECTION:{section_marker} -->'

        start_idx = doc_text.find(start_marker)
        end_idx = doc_text.find(end_marker)

        if start_idx == -1 or end_idx == -1:
            raise ValueError(f"Section markers for '{section_marker}' not found in document")

        # We need the actual document indices, not string indices.
        # Re-read the doc to get structural indices.
        doc = self.docs_service.documents().get(documentId=doc_id).execute()

        # Walk the doc to find the character positions of our markers
        char_offset = 0
        doc_start = None
        doc_end = None

        for element in doc.get('body', {}).get('content', []):
            if 'paragraph' in element:
                para_text = ''
                for part in element['paragraph'].get('elements', []):
                    if 'textRun' in part:
                        para_text += part['textRun']['content']

                if start_marker in para_text and doc_start is None:
                    # Content starts after this marker line
                    doc_start = element['endIndex']
                elif end_marker in para_text and doc_start is not None:
                    # Content ends at start of this marker line
                    doc_end = element['startIndex']
                    break

        if doc_start is None or doc_end is None:
            raise ValueError(f"Could not locate section markers for '{section_marker}' in document structure")

        if doc_end <= doc_start:
            # Empty section — just insert
            requests = [
                {
                    'insertText': {
                        'location': {'index': doc_start},
                        'text': content + '\n',
                    }
                }
            ]
        else:
            # Delete existing content, then insert new
            requests = [
                {
                    'deleteContentRange': {
                        'range': {
                            'startIndex': doc_start,
                            'endIndex': doc_end,
                        }
                    }
                },
                {
                    'insertText': {
                        'location': {'index': doc_start},
                        'text': content + '\n',
                    }
                },
            ]

        self.docs_service.documents().batchUpdate(
            documentId=doc_id,
            body={'requests': requests},
        ).execute()

        return doc_start

    def apply_formatting(self, doc_id, requests):
        """Send a batchUpdate with formatting requests. No-op if requests is empty."""
        if not requests:
            return
        self._ensure_service()
        self.docs_service.documents().batchUpdate(
            documentId=doc_id,
            body={'requests': requests},
        ).execute()

    def replace_all_content(self, doc_id, content):
        """Replace entire document body with new content."""
        self._ensure_service()
        doc = self.docs_service.documents().get(documentId=doc_id).execute()

        # Find the range of the body content
        body_content = doc.get('body', {}).get('content', [])
        if len(body_content) <= 1:
            # Doc is empty or only has structural element, just insert
            end_index = 1
        else:
            end_index = body_content[-1].get('endIndex', 1) - 1

        requests = []
        if end_index > 1:
            requests.append({
                'deleteContentRange': {
                    'range': {
                        'startIndex': 1,
                        'endIndex': end_index,
                    }
                }
            })

        requests.append({
            'insertText': {
                'location': {'index': 1},
                'text': content,
            }
        })

        self.docs_service.documents().batchUpdate(
            documentId=doc_id,
            body={'requests': requests},
        ).execute()
