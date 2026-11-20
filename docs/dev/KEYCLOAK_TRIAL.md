# Keycloak 26.8.2: what it did when tried

This note records a one-off trial of Keycloak for [decision 26](EVALUATION.md) (administrators and tenants), [decision 21](EVALUATION.md) (identity and access) and [decision 27](EVALUATION.md) (the small management cluster that will hold it). It says how the trial was run, what Keycloak did, in its own words where the words matter, and what was not tried. Nothing in JDUB is built from it. It is also the list of what to try again when the pin for Keycloak moves, because everything below was seen on one version, in one throwaway, in development mode, with no Kubernetes and no TLS. Production mode, the operator and the API server's use of the tokens are not covered, and the last two sections say so.

## How it was run

| Part | What was used |
| --- | --- |
| Program | The Linux archive `keycloak-26.8.2.tar.gz` of Keycloak 26.8.2 from its GitHub release (173,550,645 bytes, 513 entries), the newest stable release that could be found. Its SHA-1 matched the file published beside it (`7918de2786c7db466152128bea350becbd40a58f`), which shows that the download is whole and not who made it. Its SHA-256 is `dd124787283918bc597628887168333465ee2a811a389e0003569e52be7e487f`. The release names Quarkus 3.40.1.1 |
| Java | OpenJDK 21.0.12.1 from the sandbox's own packages. The archive brings no Java |
| Where | A throwaway on `127.0.0.1:8180` only. The unpacked tree was copied to a folder owned by `nobody` (the scratch folder is private to the sandbox's own user) and started with `setpriv` as that user, with no new privileges, no supplementary groups and an empty environment apart from the `KC_*` variables. It was stopped and its copy deleted afterwards |
| Start | `kc.sh start-dev --http-host=127.0.0.1 --http-port=8180`, which prints "Running the server in development mode. DO NOT use this configuration in production." It uses an embedded H2 database in the tree's `data` folder, and `start-dev` builds the server image again at each start |
| First account | `KC_BOOTSTRAP_ADMIN_USERNAME` and `KC_BOOTSTRAP_ADMIN_PASSWORD`, and in one run `kc.sh bootstrap-admin user --username NAME --password:env VARIABLE --no-prompt` before any start |
| Driven by | Python scripts written for the trial. They called the admin REST API and the token endpoint, and walked the HTML sign-in pages with a cookie jar, a parser for the page's form and PKCE (S256), so the page order and the error texts below are what a browser would be shown. A one-time code was worked out from the secret that the set-up page carries in a hidden field |
| Realm | One realm, `jdub`, made by a script (`t11_template`), and the master realm for the first account. The clients stood for a cluster each (`kubernetes-dev`, `kubernetes-prod`), for a command-line tool (`jdub-cli`) and for the reconciler (`jdub-reconciler`) |
| Not used | PostgreSQL, TLS, a container, Kubernetes, the operator, mail, a smart card, a browser and Keycloak's own console |

The programs that drove the trial are not kept in this repository. What to repeat is in the last table.

## The first start

| Question | What was seen |
| --- | --- |
| Time to a started server | 13.7 s on the first start of an empty `data` folder, after a build step of 19.7 s, and between 7.9 s and 14.3 s on the six later starts, in a sandbox that says nothing about a laptop or a DSOP |
| Who exists after the first start with the two `KC_BOOTSTRAP_ADMIN_*` variables | One account, `temp-admin`, in the master realm, with the realm roles `admin` and `create-realm` and an attribute `is_temporary_admin` set to `true`. The log says "KC-SERVICES0077: Created temporary admin user with username temp-admin". Keycloak took a four-character password |
| `GET /` | 302 to `/admin/`. With an account present the welcome page is not offered |
| Vendor defaults | Eight pairs were tried on the started server (`admin` with `admin`, `password` and `keycloak`, `keycloak` with `keycloak`, `temp-admin` with an empty password, with `temp-admin` and with `admin`, and `administrator` with `admin`), and each was refused with 400 `invalid_grant`. The log called the unknown names `user_not_found` |
| The admin token | `iss` is the master realm's address, `azp` is `admin-cli`, `aud` is `http://127.0.0.1:8180/admin/realms/master`, and the claims are `aud`, `azp`, `exp`, `iat`, `iss`, `jti`, `scope`, `sid` and `typ`: no user name and no roles |
| The master realm as made | No password policy, one-time passwords of type TOTP, registration off, `sslRequired` `external`, brute-force protection off, signatures RS256. Its clients include `admin-cli`, which is public and has direct access grants on |
| A second start with other bootstrap values | The values were ignored. `other-admin` could not sign in (400), `temp-admin` with the first start's short password still did (200), and the master realm still listed one account |
| Removing the first account | A second administrator was made, signed in, and deleted `temp-admin` (204). `temp-admin` could no longer sign in (400) and its old token was refused by the admin API (401) |
| Removing the last administrator | The last administrator deleted itself (204). Keycloak did not refuse, the sign-in then failed (400) and its old token was refused (401) |
| Getting back in | `kc.sh bootstrap-admin user` against a running server failed with H2's "Database may be already in use" (the file is locked). Against a stopped server it made `recover-admin`: "KC-SERVICES0077: Created temporary admin user with username recover-admin" |
| `bootstrap-admin user` before the first start | It made the master realm ("KC-SERVICES0050: Initializing master realm") and the account, took the password from an environment variable, and ended after a build step of 19.4 s and a start of 12.9 s. The account signed in with its 21-character password on the next start of the server |
| The welcome page, with no account and no bootstrap command | `GET /` answered 200, "Welcome to Keycloak", with the heading "Create an administrative user" and the sentence "To get started with Keycloak, you first create an administrative user.", and fields for username, email, first and last name and a password with its confirmation. It took a four-character password from 127.0.0.1 and made an account that signed in. The page is first come, first served. A request from another address was not tried |

## The realm and the 15 characters

| Question | What was seen |
| --- | --- |
| Setting the rule | A realm made through the admin API with `passwordPolicy` set to `length(15)` stored it as `length(15)`. The server information lists `length` and `maxLength` as policies |
| A new person with 14 characters, through the API | 400 `invalidPasswordMinLengthMessage`, "Invalid password: minimum length 15." With 15 characters, 201 |
| An administrator setting a password for an existing person | 14 characters were refused with the same words and 15 were taken (204) |
| Raising the rule to 20 | A person whose 15-character password was made before still signed in (200). An administrator who then set 16 characters was refused ("minimum length 20"). The rule is for new passwords and does not reach back |
| Several rules | `length(15) and notUsername and notEmail` was stored as `length(15) and notUsername(undefined) and notEmail(undefined)` |
| A person with no password | The API made the account (201). It had a password credential only after an administrator set one |
| At a person's first sign-in | An invited person's new password of 14 characters was refused on the page and one of 15 was taken. The log says `UPDATE_PASSWORD_ERROR` and `UPDATE_CREDENTIAL_ERROR`, "password_rejected", `invalidPasswordMinLengthMessage` |

## A second factor for everyone

| Route | What happened |
| --- | --- |
| The default sign-in flow, a person with no one-time-password credential | The sign-in asked for the password and nothing else, and ended |
| `Configure OTP` made a default action, a person made before | No required action was added, and the sign-in still asked for the password only |
| `Configure OTP` made a default action, a person made after | The required action `CONFIGURE_TOTP` was on the account. The password grant said 400 `invalid_grant`, "Account is not fully set up". The pages were the password, then the set-up page. After the set-up, an administrator saw two credentials, `password` and `otp`, no required action was left, and the next sign-in asked for the code |
| The same, after an administrator deleted the person's one-time-password credential (a lost phone) | No required action came back, and the next sign-in asked for the password only. The person signed in with one factor |
| A copy of the browser flow with the second-factor step required | See below. The person is made to set one up at the next sign-in, a new person too, and the same after an administrator deletes the credential |

The copy was made through the API (`browser-2fa`, 201). Keycloak names the sub-flows of a copy after it, so a script has to find them by the end of the name. In the copy `browser-2fa forms` holds the password form, required, and `browser-2fa Browser - Conditional 2FA`, which was conditional. Its two conditions (`Condition - user configured` and `Condition - credential`) were set to disabled, the sub-flow to required and its `OTP Form` to required, each with a 204, and the copy was bound as the realm's browser flow (204). Then a person with no second factor and no required action was shown the password page and then the set-up page, and the next sign-in asked for the code. After an administrator deleted her credential (204) she was shown the set-up page again. The copy also holds `Cookie`, `Identity Provider Redirector`, `Organization` and a `Kerberos` step that is disabled, as the original does. A person with a live session is let in by the cookie step. That was not tried apart from the sign-ins above.

**The way round the flow.** The password grant does not use the browser flow. A person with no second factor, signing in with `admin-cli` (public, and with direct access grants on in a new realm), was given a token with the password alone (200). A person who had a one-time-password credential was refused with the password alone (400, "Invalid user credentials"), and a try with `totp=CODE` in the form was refused too (400 `invalid_grant`); how the password grant is meant to carry a code was not looked into. Two ways stopped it:

- Turning off direct access grants for the client (204). `admin-cli` then said 400 `unauthorized_client`, "Client not allowed for direct access grants", and a client that still allowed it (`sam-trial`) still gave a token.
- A client policy for the whole realm, with the executor `reject-ropc-grant` set to `"auto-configure": "true"`. The password grant was then refused for every client, even one that still allowed it ("resource owner password credentials grant is prohibited."), and a client that was made or updated afterwards was stored with direct access grants off. With the executor's configuration empty, the next update of any client failed with HTTP 500: the log has a `NullPointerException` in `RejectResourceOwnerPasswordCredentialsGrantExecutor$Configuration.isAutoConfigure()`. Setting `auto-configure` to `true` cured it.

**What the script had to know.** The key of a one-time code is the bytes of the hidden field `totpSecret` on the set-up page, taken as text. It is not the code that the page shows a person to type. A code is taken once: with the realm's defaults (TOTP, HmacSHA1, 6 digits, 30 seconds, look-ahead 1) a second try inside the same 30 seconds was refused ("Invalid authenticator code."), and the codes of the step before and the step after were taken. A test that signs in twice in 30 seconds with one secret needs the next step's code.

## The tokens

| Question | What was seen |
| --- | --- |
| The ID token of a person who is in two groups, asked for by a client for one cluster and by a client for another | `aud` and `azp` were the asking client (`kubernetes-dev`, then `kubernetes-prod`). `iss` was `http://127.0.0.1:8180/realms/jdub`, taken from the address that the request used. `exp` minus `iat` was 300 seconds |
| The group claim | `groups` held the full path of every group the person is in, `["/platform/deployers", "/env/prod/tenants/acme/owners"]`, in the ID token and in the access token of both clients. A client got every group, not the ones for it |
| The other claims of the ID token | `at_hash`, `auth_time`, `email`, `email_verified`, `family_name`, `given_name`, `name`, `nonce`, `preferred_username`, `sid`, `sub` and `typ`, with `jti` and `exp` |
| The access token | `aud` was `account`, and `realm_access.roles` had `default-roles-jdub`, `offline_access` and `uma_authorization`. `expires_in` was 300 and `refresh_expires_in` 1800 |
| `Full scope allowed` | The log warns once for each client at its first token, for example "Client 'sam-trial' in the realm 'jdub' has 'Full scope allowed' switch enabled. This client switch is deprecated and will be removed in the future." The clients of the trial all had it on. Whether a token still carries what JDUB needs with it off was not tried |
| PKCE | A client with it required refused a sign-in without `code_challenge_method` ("Missing parameter: code_challenge_method") |

## The deployers and the admin API

| Question | What was seen |
| --- | --- |
| The roles of a realm's `realm-management` client | `create-client`, `impersonation`, `manage-authorization`, `manage-clients`, `manage-events`, `manage-identity-providers`, `manage-organizations`, `manage-realm`, `manage-users`, `query-clients`, `query-groups`, `query-organizations`, `query-realms`, `query-users`, `realm-admin`, `view-authorization`, `view-clients`, `view-events`, `view-identity-providers`, `view-organizations`, `view-realm` and `view-users`. `realm-admin` is a composite of the others |
| `realm-admin` given to the group `/platform/deployers` (204) | A deployer's access token held `realm-admin` and every other role of `realm-management` in `resource_access` |
| That deployer's token from a client with no admin-API scope | `aud` was `["realm-management", "account"]`, and the admin API said 401 |
| The same, with the client scope `kc-admin-api` added as a default scope of the client (204) | `aud` also held `http://127.0.0.1:8180/admin/realms/jdub`. `GET` users of `jdub`: 200. `POST` a group: 201. `GET` the realms: 200 (it listed `jdub`). `GET` the server information: 200. `GET` users of `master`: 403. `POST` a new realm: 403 |
| A maintainer with no `realm-management` role | The same scope gave her the audience, and `GET` users of `jdub` said 403 |
| A deployer removed from the group (204), then the old token | 403 from the admin API at once, though the token still lists the roles. The token's own roles are not what the admin API checks |
| Ending the deployer's sessions (204), then the same token | 401 |
| The audience of the admin API | It names the address of the request: `http://127.0.0.1:8180/admin/realms/jdub`. With a fixed host name in production it would name that, and the `kc-admin-api` scope has to match it. Not tried |

What a person with a token for a cluster's client, and a Kubernetes API server, would do is not covered, because there was no API server. Keycloak's own admin API checking the current roles is not a statement about how long a Kubernetes token lives: that is the 300 seconds above.

## A service identity

| Question | What was seen |
| --- | --- |
| The client | `jdub-reconciler` was made as a confidential client with a service account (`service-account-jdub-reconciler`), given `manage-users`, `view-users`, `query-users` and `query-groups` of `realm-management` (204). Its secret is of type `secret`, 86 characters |
| A token with the client's secret | 200, `aud` `["realm-management", "account"]`, `azp` `jdub-reconciler`, `preferred_username` `service-account-jdub-reconciler`, `expires_in` 300, and no refresh token |
| The admin API with that token | 401 until `kc-admin-api` was added to the client (204). Then `GET` users: 200, `POST` a user: 201, `GET` clients: 403 (`view-clients` not given), `PUT` the realm: 403 (`manage-realm` not given), `GET` users of `master`: 403 |
| Replacing the secret with the plain regenerate | The old secret was refused at once (401, `unauthorized_client`, "Invalid client or Invalid client credentials"). The new one worked. A token made before the replacement still read the users (200) until it ended |
| Replacing it with a client policy that has the executor `secret-rotation` | Applied to any client, with the new secret valid for 600 seconds and the rotated one for 30 seconds, as set for the trial. After a regenerate (200) the old secret still gave a token (200) and the new one did too. The client's attributes held `client.secret.rotated`, `client.secret.rotated.creation.time`, `client.secret.rotated.expiration.time`, `client.secret.creation.time` and `client.secret.expiration.time`, and the admin API showed the rotated secret as `type: secret`. After 40 seconds the old secret was refused (401, `unauthorized_client`) and the new one worked |
| Updating a client under that policy | The update that was meant to start a rotation returned HTTP 500 while the executor `reject-ropc-grant` had an empty configuration (see above), and changed nothing: the secret was the same afterwards. A regenerate was what rotated it. Whether an update alone rotates a secret that has passed its period was not tried |

## An invited person

The template script made the realm (the 15-character rule, brute-force protection with a failure factor of 5, the client policy, the copy of the browser flow bound, the `groups` client scope, `jdub-cli` with PKCE, `kc-admin-api` and the groups claim, `kubernetes-dev`, the group `/platform/deployers` with `realm-admin`) and then a person with a temporary password. Its first run passed 16 of 20 checks. The four that failed were a mistake in my test: a string that I had counted as 14 characters had 15, so Keycloak took it as the person's new password and the checks after it used a password that was no longer hers. A second script, with the lengths checked in the script, then ran the invited person:

| Step | What was seen |
| --- | --- |
| The person is made with a temporary password | The required action `UPDATE_PASSWORD` was on the account, and the password grant was refused (`unauthorized_client`, "Client not allowed for direct access grants") |
| The first sign-in | The pages were the password, the second-factor set-up, and the new password. The second factor comes first. A new password of 14 characters was refused on the page, and the page was shown again |
| The second try | The password, the code, and the new password of 15 characters, and the sign-in ended with a code for the client |
| The next sign-in | The password and the code, and nothing else (re-run after the lock-out below) |
| A token for `jdub-cli` | `aud` held the admin API of `jdub`. The admin API accepted it for `jdub` (200) and refused `master` (403), and `groups` was `["/platform/deployers"]` |

**A lock-out.** Failed attempts of my own test (5 `invalid_user_credentials` in that run's log) put a person under a temporary lock-out, and the 28 sign-ins that followed in the run were each logged as `LOGIN_ERROR` with `error="user_temporarily_disabled"`. The page showed the same words as for a wrong password, "Invalid username or password" (in the English theme file of 26.8.2, which I read in the unpacked archive on 18 Nov, `accountTemporarilyDisabledMessage` and `invalidUserMessage` are both "Invalid username or password."), so a person who is locked is not told so. The admin API's brute-force record for the person said `disabled: true`, `numFailures: 2` and `numSecondaryAuthFailures: 2`, and `DELETE` on `attack-detection/brute-force/users/ID` cleared it (204): every field went to zero and `disabled` to false. I did not work out why the record held two failures when the factor was 5.

## What was seen about the process

| Question | What was seen |
| --- | --- |
| Memory | At the end of the last run, 6 minutes 42 seconds after its start, 573,880 kB resident (VmRSS, and the same as its peak), after that run's checks. Readings earlier in the trial were between about 490 and 510 MiB. The start script's options were `-Xms64m -Xmx512m`, `-XX:MetaspaceSize=96M`, `-XX:MaxMetaspaceSize=256m` and G1. 46 threads, 256 open files. That is one process with H2 and no real load |
| Disk | The unpacked archive is 183.0 MiB, of which `lib` is 168.6 MiB (counted on 18 Nov on the unpacked archive that the copy was made from; the copy itself is deleted). The `data` folder of the copy, H2 with the master realm and `jdub`, was 1.7 MB at the end |
| Listening | `127.0.0.1:8180`, and one more TCP port on 127.0.0.1 chosen at random (45335 in the last run). It answered nothing to an HTTP request or to a line of text within 3 seconds. Not identified |
| Warnings that repeat | "Deprecated features identity-brokering-api:v1, twitter-broker:v1 enabled by default", and "The option `shouldAttachRoute` is deprecated and will be removed in a future release" |

## What was not tried

The operator and the Secret it makes for the first administrator, including what happens to a running or restarting pod when that Secret is deleted; production mode (`start`) with a fixed host name, TLS and `--optimized`; PostgreSQL; two nodes, and the extra port; a Kubernetes API server reading these tokens (the authentication file, the audiences, the user and group rules, the prefix); the welcome page from another address; fine-grained admin permissions for a delegated maintainer; smart-card sign-in; recovery codes, WebAuthn and mail (the copy of the flow has the first two disabled, and there was no mail server); how the password grant is meant to carry a code; a restore of the database from a copy; an upgrade from an earlier version; FIPS mode; Keycloak behind a Gateway with forwarded headers; the admin console in a browser (and so the temporary-account banner's words); automatic secret rotation at real periods (90 days and 2 days), and by an update alone; `Full scope allowed` switched off; and any load.

## What to repeat when the pin for Keycloak moves

| # | Check |
| --- | --- |
| 1 | `length(15)` is still accepted, and still refuses 14 characters for a new person, an administrator's reset and a person's first password |
| 2 | The copy of the browser flow with the second factor required still makes a new person set one up, and a person whose credential was deleted |
| 3 | The password grant is refused for a person with no second factor, through the policy executor `reject-ropc-grant` with `auto-configure` set, and an empty configuration is still the cause of the 500 or has been fixed |
| 4 | A deployer's token has the admin API's audience only with `kc-admin-api`, and the admin API accepts it for the realm and refuses `master` |
| 5 | Removing a person from the deployers' group gives 403 at once, and ending the sessions gives 401 |
| 6 | The `secret-rotation` policy still keeps two live secrets for the two periods, and a plain regenerate still ends the old one at once |
| 7 | `bootstrap-admin user` before the first start makes the account, and against a running server it still needs the node stopped |
| 8 | The first account is still `temp-admin` with `is_temporary_admin`, the bootstrap values are still ignored after the first start, and the welcome page is still offered only when there is no account |
| 9 | The first sign-in of an invited person still goes second factor, then new password, and a locked person is still shown the words of a wrong password |
| 10 | The memory, disk and start time in the table above, on a machine that is JDUB's own |
