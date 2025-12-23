import logging
import msal


logger = logging.getLogger(__name__)


class AzureAuthenticator:
    """Handle Azure AD authentication using Service Principal"""

    def __init__(self, tenant_id: str, client_id: str, client_secret: str):
        self.tenant_id = tenant_id
        self.client_id = client_id
        self.client_secret = client_secret
        self.authority = f"https://login.microsoftonline.com/{tenant_id}"
        self.access_token = None
        self.token_expiry = None

    def get_token(self, scope: str) -> str:
        """Acquire OAuth2 token using client credentials flow"""
        app = msal.ConfidentialClientApplication(
            self.client_id,
            authority=self.authority,
            client_credential=self.client_secret,
        )

        result = app.acquire_token_for_client(scopes=[scope])

        if "access_token" in result:
            self.access_token = result["access_token"]
            self.token_expiry = result.get("expires_in")
            logger.info("Azure AD token acquired successfully")
            return self.access_token
        else:
            error = result.get("error", "Unknown error")
            error_desc = result.get("error_description", "")
            raise Exception(f"Token acquisition failed: {error} - {error_desc}")


