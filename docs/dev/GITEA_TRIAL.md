# Gitea 1.27.3: what it did when tried

This note records a one-off trial of Gitea for [decision 25](EVALUATION.md) (Git access: maintainers in Gitea, customers in GitLab, and a sign-in that is already made). It says how the trial was run, what Gitea did, in its own words where the words matter, and what was not tried. Nothing in JDUB is built from it. It is also the list of what to try again when the pin for Gitea moves, because everything below was seen on one version.

## How it was run

| Part | What was used |
| --- | --- |
| Program | The Linux (amd64) binary of Gitea 1.27.3 from its GitHub release, the newest stable release that could be found on 16 Nov 2026. Its SHA-256 matched the checksum file beside it (`4da93c2c10b6980c359bcb86d5573ebfd7770e2e151756534edee24c8c12d971`), which shows that the download is whole and not who made it. The signature file was downloaded and not checked |
| Where | A throwaway, run as an unprivileged user on `127.0.0.1` only, with its own empty working folder and a clean environment. It was stopped and deleted afterwards |
| Settings | SQLite, `DISABLE_REGISTRATION = true`, `DISABLE_SSH = true`, Actions off, mail off. Every other setting was left at its default, including the sign-in section's auto-registration and account linking |
| Sign-in provider | A small program written for the trial that stands in for Keycloak: an OpenID discovery document, a login redirect that signs in whoever the test names, a token endpoint and a key list, with the ID token signed with RS256. The claims were `sub`, `preferred_username`, `email`, `email_verified`, `name`, `groups` (full paths such as `/env/prod/maintainers`) and `ssh_keys`. Gitea's source was made with `gitea admin auth add-oauth` and its group, administrator, team-map, removal, SSH-key and full-name settings |
| Not used | PostgreSQL, TLS, a container, Actions, SSH, and Keycloak itself |

The programs that drove the trial are not kept in this repository. What to repeat is in the last table.

## What happened at a first sign-in

| What was set up before | Result of the first sign-in |
| --- | --- |
| A local account with the person's name and email, made by the administrator API | The "Link Account" page. The account was not changed, and its login name stayed empty |
| An account made with `login_name` set to the identity's `sub` claim and `source_id` set to the OIDC source | The dashboard of that same account (same id) with no page in between. The group claim added the person to the team that the map names, and the SSH key in the `ssh_keys` claim appeared on the account with a title that starts `keycloak-SHA256:` |
| No account, with registration off | The "Link Account" page, whose words include "Registration is disabled. Please contact your site administrator." No account was made |
| An account of the second kind, and the administrators' group in the claim | `is_admin` true after the first sign-in. At the next sign-in without that group in the claim it was false again |
| An account of the second kind, in two mapped groups, then a sign-in with one of them left out, with team removal on | The person left the team of the group that was left out. A membership of a mapped team that an administrator had added by hand was also removed at the next sign-in. A membership of a team that the map does not name was kept |
| An account of the second kind with `prohibit_login` set | The sign-in ended on a page titled "Sign-In Prohibited". When the setting was cleared, the next sign-in worked |

The pairing is by `sub`: the first lookup at sign-in is for an account whose login name is the identity's id and whose source is the OIDC source. A person made again in the identity provider with a new id would not match and would see the "Link Account" page.

## Tokens

| Question | What was seen |
| --- | --- |
| Making a token for an account that has no password | `gitea admin user generate-access-token --username NAME --token-name NAME --scopes SCOPES --raw` printed the token only, 40 characters. Its flags are `--username`, `--token-name`, `--scopes` and `--raw`, and there is none for an end date |
| What a token is | The API's description of a token to make has only a name and scopes, and a token as read back has `created_at`, `id`, `last_used_at`, `name`, `scopes`, `sha1` and `token_last_eight`. There is no expiry |
| Scopes used | `write:repository`, `read:repository`, `read:organization`, `read:user` and `read:package` were accepted. A token with `write:repository` alone could clone. Whether other scopes are needed for the package registry or for Actions was not tried |
| Listing and deleting a person's tokens as the administrator | An administrator can list a person's tokens, with name, scopes, last eight characters and last use. Whether the `sha1` field, which holds the secret when a token is made, is empty in a listing was not checked. `DELETE /api/v1/users/NAME/tokens/TOKEN` returned 204 both without and with the `Sudo` header, and a token deleted without it was refused at once (401) |
| The command line has no way to list or delete tokens | `gitea admin user` has `create`, `list`, `change-password`, `delete`, `generate-access-token` and `must-change-password`. Deleting goes through the API |

## What `git` said

Real `git` 2.43, a credential helper that supplied the user name and token, and prompts off. The HTTP statuses are from `GIT_CURL_VERBOSE`.

| Case | HTTP | What git printed |
| --- | --- | --- |
| A good token with `read:repository`, reading | 401 then 200 | The refs, exit 0 |
| A token limited to `read:repository`, pushing | 401 then 403 | `remote: Forbidden` and `fatal: unable to access '...': The requested URL returned error: 403` |
| A good token for a person whose team has only read on the repository, pushing | Not recorded | `remote: error: User permission denied for writing.` then `! [remote rejected] HEAD -> main (pre-receive hook declined)` |
| A wrong token | 401 | `remote: Failed to authenticate user` and `fatal: Authentication failed for '...'` |
| A token that the administrator had deleted | 401 | The same two lines as a wrong token |
| No credential at all, with prompts off | 401 | `fatal: could not read Username for 'http://127.0.0.1:3300': terminal prompts disabled` |
| A good token, account with `prohibit_login` set | 401 then 200 | `fatal: .../info/refs not valid: could not determine hash algorithm; is this a git repository?`. The API said 403: "This account is prohibited from signing in, please contact your site administrator." After the setting was cleared the same token worked |
| A private repository that none of the person's teams lists | Not recorded | `remote: Repository not found` and `fatal: repository '...' not found` |
| A branch that only one team may push to, pushed to by a person outside the team | Not recorded | `remote: error: Not allowed to push to protected branch NAME` and `! [remote rejected] HEAD -> NAME (pre-receive hook declined)` |
| A tag that only one team may create, pushed by a person outside the team | Not recorded | `Tag NAME is protected` and `pre-receive hook declined` (from the first run of the trial, whose output file was not kept) |

Two different refusals for "can read, cannot push" (a token's scope, which is an HTTP 403, and a team's rights, which are a hook's message) and a third, misleading one for a disabled account, are the reason SAM's sign-in check treats a rights refusal as its own kind and not as a bad token.

## Teams, rights, branches and tags

- A team has a permission and a map of rights for each unit (`units_map`). The team's own `permission` was read back as `none` while the unit map carried `write`, so the map is what to set and read.
- A team lists its repositories (`includes_all_repositories` false, then `PUT /teams/ID/repos/ORG/REPO`). A person in several teams has the rights of all of them, repository by repository. A private repository that none of a person's teams lists is "Repository not found" to them, though other repositories of the same organisation are visible.
- A branch protection with `enable_push_whitelist` and `push_whitelist_teams` let a member of the named team push and refused a person who had write on the repository and was not in the team.
- A tag protection with a team allow-list behaved the same way for creating tags.
- Restricting merges to a team and protecting a path inside a branch were not tried.

## SSH keys and the command-line surface

- `POST /api/v1/admin/users/NAME/keys` returned 201 for a public key, and the key was listed. A key carried in a claim was added with a title that starts `keycloak-SHA256:`. A push over SSH was not tried, because SSH was off.
- `gitea admin auth add-oauth` has flags for the discovery address, the scopes, the group claim name, the administrators' group, the group-to-team map, team removal, the SSH-key claim name and the full-name claim name. Its flags were read from its own help text.

## One reading of memory

After the whole trial, `ps` showed the Gitea process at about 165 MiB resident (168,812 KiB). That is one reading, taken after some requests and a few small pushes, with SQLite, no runner and no real repositories, in a sandbox. It says nothing about a laptop or a DSOP.

## What was not tried

Keycloak itself; PostgreSQL; TLS with JDUB's own CA; Gitea in a container; a push over SSH; Actions and who may re-run a pipeline; restricting merges to a team; protecting a path inside a branch; making a token through the API as the administrator with the `Sudo` header; the flags of `gitea admin user create`; the package registry's scopes; and everything about GitLab.

## What to repeat when the pin for Gitea moves

| # | Check |
| --- | --- |
| 1 | An account made with `login_name` equal to the identity's `sub` and `source_id` set is the one a first sign-in lands on |
| 2 | A local account with the same name and email is not used, and a person with no account makes none while registration is off |
| 3 | The group claim sets the teams and the administrator flag on each sign-in, and takes them away when the claim no longer holds the group |
| 4 | `generate-access-token --raw` still prints only the token, and the API still has no expiry |
| 5 | The words and statuses in the table above, for a bad token, a token that is too narrow, a team's rights, a disabled account and a repository that is not visible |
| 6 | A deleted token is refused at once, and `prohibit_login` ends both the token and the sign-in |
| 7 | A branch and a tag that only one team may write |
