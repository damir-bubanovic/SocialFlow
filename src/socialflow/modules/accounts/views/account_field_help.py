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
        "2. Select graph.facebook.com, your configured SocialFlow Meta app "
        "and User Token. Use a Facebook account with permission to create "
        "content on the intended Page.\n"
        "3. Select pages_show_list, pages_read_engagement and "
        "pages_manage_posts. Click Generate Access Token and authorize "
        "the intended Page.\n"
        "4. Open Meta's Access Token Debugger at "
        "developers.facebook.com/tools/debug/accesstoken/. "
        "Debug the token and, if Extend Access Token is available, "
        "use it to obtain a long-lived user token (typically 60 days). "
        "Check the token type (User), validity, granted permissions "
        "and both expiration dates.\n"
        "5. Paste the long-lived user token here and click Discover Pages. "
        "Select the intended Page and create or save the account.\n\n"

        "SocialFlow retrieves the selected Page access token and stores it "
        "securely when you create or save the account. A Page token derived "
        "from a long-lived user token can have no scheduled expiration, "
        "but Meta can still revoke it. Data access may also expire. "
        "Verify connection checks Page access, not all publishing permissions.\n\n"

        "SocialFlow securely stores the User access token when you "
        "create or save the account. When reopening the account, "
        "the actual saved token is restored in a masked state.\n\n"

        "Click the eye button to reveal the token, then click the "
        "copy button to copy it for comparison with Meta's Access "
        "Token Debugger. A stored token is not "
        "necessarily still valid. Discover Pages checks whether "
        "it can be used to retrieve your Pages. Do not share tokens or "
        "screenshots that expose them.\n\n"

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

_INSTAGRAM_API_DOCUMENTATION = (
    "https://www.postman.com/meta/instagram/collection/6yqw8pt/instagram-api"
)


INSTAGRAM_USER_ID_HELP = FieldHelp(
    tooltip="Enter the numeric ID of your linked Instagram professional account.",
    details=(
        "1. Switch your Instagram account to a Business or Creator account. "
        "Link it to a Facebook Page that you manage.\n"
        "2. Set up Instagram API with Facebook Login in your Meta app "
        "and generate a User Access Token as described in Access token help.\n"
        "3. Open Graph API Explorer, select graph.facebook.com and GET. "
        "With that token, submit:\n"
        "me/accounts?fields=id,name,instagram_business_account{id,username}\n\n"

        "Find the intended Facebook Page in the response. Copy the id "
        "inside instagram_business_account, not the outer Facebook Page ID. "
        "If the Instagram account is missing, check the Page link and "
        "granted permissions."
    ),
    documentation_url=_INSTAGRAM_API_DOCUMENTATION,
)


INSTAGRAM_USERNAME_HELP = FieldHelp(
    tooltip="Enter the username returned for your Instagram account.",
    details=(
        "Use the same Graph API Explorer response described in Instagram "
        "User ID help. Copy username from instagram_business_account. "
        "Enter the username without the @ prefix, not your display name "
        "or profile URL.\n\n"

        "You can also submit a GET request on graph.facebook.com using "
        "your Instagram User ID:\n"
        "INSTAGRAM_USER_ID?fields=id,username\n\n"

        "Replace INSTAGRAM_USER_ID with the numeric ID you retrieved."
    ),
    documentation_url=_INSTAGRAM_API_DOCUMENTATION,
)


INSTAGRAM_ACCESS_TOKEN_HELP = FieldHelp(
    tooltip="Use an Instagram-capable access token obtained through Facebook Login.",
    details=(
        "1. In Meta for Developers, add the Instagram content management "
        "use case and configure API setup with Facebook Login. "
        "Use a professional Instagram account linked to a Facebook Page.\n"
        "2. Open developers.facebook.com/tools/explorer/. Select "
        "graph.facebook.com, your Meta app and User Token. Do not select "
        "graph.instagram.com or Generate Instagram Access Token.\n"
        "3. Select pages_show_list, pages_read_engagement, instagram_basic "
        "and instagram_content_publish. Also select business_management "
        "if your Meta setup requests it. Click Generate Access Token "
        "and authorize the intended Page and Instagram account.\n"
        "4. Use developers.facebook.com/tools/debug/accesstoken/ to debug "
        "and extend the User token if available. Check validity, granted "
        "permissions, token type and both expiration dates.\n"
        "5. For publishing setup, use the linked Page Access Token. With "
        "the User token, submit a GET request:\n"
        "me/accounts?fields=id,name,access_token,instagram_business_account\n"
        "Copy access_token for the intended linked Page. This response "
        "contains secrets; never share it.\n"
        "6. Test the chosen token with GET "
        "INSTAGRAM_USER_ID?fields=id,username on graph.facebook.com. "
        "Paste the verified token here, create or save the account, "
        "and click Verify connection.\n\n"

        "A User token may pass the read-only verification; this does not "
        "prove publishing access. A Page token with no scheduled expiration "
        "may still become invalid.\n\n"

        "SocialFlow securely stores the access token when you create "
        "or save the account. When reopening the account, the actual "
        "saved token is restored in a masked state.\n\n"

        "Click the eye button to reveal the token, then click the copy "
        "button to copy it for comparison with Meta's Access Token "
        "Debugger. Do not share tokens or screenshots that expose them.\n\n"

        "Leaving this field unchanged or empty when saving preserves "
        "the stored token for the same Instagram User ID.\n\n"

        "Changing the Instagram User ID clears the restored token "
        "and requires a replacement access token. Enter a new token "
        "when you need to renew access. Never enter your password "
        "or app secret."
    ),
    documentation_url=_INSTAGRAM_API_DOCUMENTATION,
)

INSTAGRAM_DISCOVERY_USER_TOKEN_HELP = FieldHelp(
    tooltip="Enter a Meta User Access Token to discover Instagram accounts.",
    details=(
        "Use a User Access Token generated through Instagram API "
        "with Facebook Login. See Access token help for the token "
        "generation procedure.\n\n"
        "Click Discover Accounts to retrieve Instagram professional "
        "accounts linked to your accessible Facebook Pages.\n\n"
        "This User token is used for account discovery and is stored "
        "securely when you create or save the account. It is stored "
        "separately from your Instagram publishing access token.\n\n"

        "When reopening the account, the saved User token is restored "
        "in a masked state. Click the eye button to reveal it and "
        "the copy button to copy it.\n\n"

        "Discovery is optional when configuring an Instagram account "
        "manually. This field may remain empty if you do not use "
        "account discovery.\n\n"

        "Leaving this field unchanged or empty when saving preserves "
        "any previously stored User token."
    ),
    documentation_url=_INSTAGRAM_API_DOCUMENTATION,
)


INSTAGRAM_ACCOUNT_SELECTOR_HELP = FieldHelp(
    tooltip="Select a discovered Instagram account.",
    details=(
        "After discovery, select the intended Instagram account. "
        "SocialFlow fills in its Instagram User ID, username and "
        "linked Page Access Token.\n\n"
        "The selected credentials are not saved until you create "
        "or save the account. You can also enter the account "
        "settings manually."
    ),
    documentation_url=_INSTAGRAM_API_DOCUMENTATION,
)