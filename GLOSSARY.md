# Kite Orderflow Terminal

A local terminal that streams Zerodha Kite ticks for NIFTY, BANKNIFTY and SENSEX derivatives and visualizes orderflow, SMC levels and options capital flow.

## Language

### Kite authentication

**API key**:
The public identifier of the user's Kite Connect developer app.
_Avoid_: Client ID, app key

**API secret**:
The private credential of the Kite Connect developer app, used only to exchange a request token for an access token.
_Avoid_: Client secret, app secret

**Request token**:
A one-time value Kite returns after a successful login, valid only to be exchanged for an access token.
_Avoid_: Login token, auth code

**Access token**:
The daily session credential that authorizes all Kite API and ticker calls; it expires each morning around 06:00 IST.
_Avoid_: Kite access, session token, token (unqualified)

**Credentials**:
The set of user-specific secrets the terminal needs: API key, API secret, access token, and the optional user ID, password and TOTP secret for automated login.
_Avoid_: Settings, config
