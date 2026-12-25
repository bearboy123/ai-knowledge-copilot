# Rotate a GitHub Token

## When to rotate
Rotate a token when it may have leaked, when its owner leaves the team, or on the scheduled 90-day cycle. Never paste a token into a chat, ticket, or commit.

## Create the replacement
1. Open the token settings for the bot account.
2. Create a fine-grained token with the least scopes the job needs, for example `contents: read` and `pull_requests: write`.
3. Set an expiry of no more than 90 days.
4. Copy the token once. It is shown only at creation.

## Store it
Update the secret in the CI secret store. Do not write it to a `.env` file that could be committed:

```bash
gh secret set SYNC_TOKEN --repo example-org/docs --body-file -
```

Paste the new value on stdin so it does not appear in shell history.

## Check the new token
```bash
GH_TOKEN="$NEW_TOKEN" gh api user --jq .login
```

Expect the bot login. An error such as `HTTP 401: Bad credentials` means the value was copied incorrectly or has expired.

## Revoke the old token
Revoke the old token only after the first scheduled run succeeds with the new one. Revoking early breaks jobs that have not yet picked up the new secret.

## Audit
Record the rotation date and the new expiry in the team's secrets log. Set a reminder 14 days before expiry.
