"""Help text for account setup and platform-specific fields."""

from socialflow.ui.widgets import FieldHelp


_WORDPRESS_PASSWORD_DOCUMENTATION = (
    "https://developer.wordpress.org/advanced-administration/"
    "security/application-passwords/"
)

ACCOUNT_NAME_HELP = FieldHelp(
    tooltip="Choose a name to identify this account in SocialFlow.",
    details=(
        "Enter a descriptive name for this connection, such as My WordPress "
        "Site. This name is used inside SocialFlow and does not have to match "
        "your username or website name."
    ),
)

PLATFORM_HELP = FieldHelp(
    tooltip="Select the service this account will connect to.",
    details=(
        "Choose WordPress, Facebook or Instagram. SocialFlow will display "
        "the account settings for the selected platform."
    ),
)

WORDPRESS_SITE_URL_HELP = FieldHelp(
    tooltip="Enter the HTTPS address of your WordPress site.",
    details=(
        "Enter your WordPress site address, for example https://example.com. "
        "If WordPress is installed in a subdirectory, include that path. "
        "Do not include /wp-admin/, /wp-login.php or a post URL."
    ),
)

WORDPRESS_USERNAME_HELP = FieldHelp(
    tooltip="Enter your WordPress login username, not your display name.",
    details=(
        "Log in to your WordPress dashboard and go to Users > Profile "
        "(or Profile). Copy your Username into this field.\n\n"
        "Use the same account that creates the application password. "
        "It can be your administrator username, but an account with the "
        "permissions needed for your intended publishing actions is enough."
    ),
    documentation_url=_WORDPRESS_PASSWORD_DOCUMENTATION,
)

WORDPRESS_PASSWORD_HELP = FieldHelp(
    tooltip=(
        "Use a generated WordPress application password, "
        "not your login password."
    ),
    details=(
        "1. Log in to your WordPress dashboard with your usual credentials.\n"
        "2. Open Users > Profile (or Profile).\n"
        "3. Find the Application Passwords section.\n"
        "4. Enter SocialFlow as the new password name and select "
        "Add New Application Password.\n"
        "5. Copy the generated password into this field.\n\n"
        "The generated password is shown only once. If you have lost it, "
        "create a new one and revoke the old one if it is no longer needed. "
        "Do not enter your normal WordPress login password.\n\n"
        "If Application Passwords is not available, check that your site "
        "uses HTTPS and ask your site administrator about any restrictions."
    ),
    documentation_url=_WORDPRESS_PASSWORD_DOCUMENTATION,
)

_FACEBOOK_TOKEN_DOCUMENTATION = (
    "https://developers.facebook.com/docs/facebook-login/"
    "guides/access-tokens/get-long-lived/"
)

FACEBOOK_USER_TOKEN_HELP = FieldHelp(
    tooltip="Enter a Facebook user access token to discover your Pages.",
    details=(
        "1. Open Meta's Graph API Explorer at "
        "developers.facebook.com/tools/explorer/.\n"
        "2. Select your SocialFlow Meta app and generate a User Access Token "
        "using a Facebook account that can create content on your Page.\n"
        "3. Grant pages_show_list, pages_read_engagement and "
        "pages_manage_posts.\n"
        "4. Open Meta's Access Token Debugger at "
        "developers.facebook.com/tools/debug/accesstoken/. "
        "Debug the token and, if Extend Access Token is available, "
        "use it to obtain a long-lived user token (typically 60 days).\n"
        "5. Paste the long-lived user token here and click Discover Pages.\n\n"
        "SocialFlow retrieves the selected Page access token and stores it "
        "securely when you create or save the account. A Page token derived "
        "from a long-lived user token can have no scheduled expiration, "
        "but Meta can still revoke it.\n\n"
        "SocialFlow securely stores the User access token when you "
        "create or save the account. When reopening the account, "
        "the actual saved token is restored in a masked state.\n\n"
        "Click the eye button to reveal the token, then click the "
        "copy button to copy it for comparison with Meta's Access "
        "Token Debugger. A stored token is not "
        "necessarily still valid. Discover Pages checks whether "
        "it can be used to retrieve your Pages.\n\n"
        "Leaving this field empty when saving preserves any "
        "previously stored User token.\n\n"
        "Enter a new user access token only when you need to "
        "rediscover Pages or renew access.\n\n"
        "Do not enter your Facebook password, app secret or Page access "
        "token in this field."
    ),
    documentation_url=_FACEBOOK_TOKEN_DOCUMENTATION,
)

FACEBOOK_PAGE_SELECTOR_HELP = FieldHelp(
    tooltip="Shows the saved Page or lets you choose a discovered Page.",
    details=(
        "For an existing account, the saved Page is displayed here. "
        "This is the stored Page selection, not a new discovery result. "
        "Use Verify connection to check the saved credentials.\n\n"
        "To connect another Page or renew access, enter a valid user "
        "access token and click Discover Pages. Select the intended Page "
        "and save changes. SocialFlow fills in its Page ID and name.\n\n"
        "If the Page is missing from discovery results, check your "
        "Meta app permissions and Page access."
    ),
)

FACEBOOK_PAGE_ID_HELP = FieldHelp(
    tooltip="The unique numerical ID of the selected Facebook Page.",
    details=(
        "SocialFlow fills in the Page ID when you select a discovered Page. "
        "This identifies the publishing destination in the Graph API. "
        "It is not your personal profile ID, Page URL or username.\n\n"
        "Keep the discovered ID unchanged. Changing it invalidates the "
        "selected Page token. To connect another Page, discover and select it."
    ),
)

FACEBOOK_PAGE_NAME_HELP = FieldHelp(
    tooltip="The name of the Facebook Page you selected.",
    details=(
        "SocialFlow fills in the Page name from the selected discovery result. "
        "Use it to confirm that you selected the correct publishing "
        "destination. This is different from the Name field, which is your "
        "own label for the connection inside SocialFlow."
    ),
)