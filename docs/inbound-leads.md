# Inbound leads

Leads that come to you: someone filled in a form on your site, or asked to hear from you somewhere your agent can see. Sellbird records each one as a person, with what they sent, and drafts a first answer that waits for your approval.

## What Sellbird can and cannot do here

A local Sellbird install reads from providers it can reach. A self-hosted install with a public HTTPS proxy can also receive a Google Ads webhook.

- **It can** read an inbox, check selected Meta Instant Forms, be handed a lead by your agent, and take one from the command line.
- **It cannot** host a form, a landing page or a booking page. Keep the form tool you already have.

## Ways a lead arrives

**1. Form emails.** Every form tool can email you each submission. Send those emails to an inbox Sellbird reads (Gmail, Microsoft 365 or SMTP), or forward them there, and each one becomes a lead on the next cycle.

Sellbird treats an email as a form notification when:

- its sender is listed under `inbound.form_senders` (an address, or a domain for everyone at it), or
- its sending domain belongs to a form tool Sellbird knows (`KNOWN_FORM_SENDERS` in `sellbird/form_mail.py`), unless you set `inbound.known_form_tools: false`.

A form plugin on your own website usually sends from your own address. List that address:

```yaml
inbound:
  form_senders:
    - "forms@example.com"
```

The submitter's address is read from the email's Reply-To when the tool sets it, else from a field called Email, else from the first address in the text that is not yours. Their name, phone, company and message are read from the "Question: answer" lines. No model is involved in reading the email.

If a known tool's email has nobody's address in it (a receipt, a newsletter), it is not a lead and is ignored. If an email from a sender *you* listed cannot be read, it is kept under Inbound → Leads marked "Read it yourself", so nothing you pointed at Sellbird is dropped silently.

**2. Your agent.** With the local MCP server installed (`sellbird mcp install`), your agent has three tools:

| Tool | What it does |
|---|---|
| `lead_add` | Add a lead from anywhere the agent can read: a form tool, a voicemail, a message, a referral. Needs an email or a phone. Can carry a first answer. |
| `lead_answer_draft` | Draft the first email to a lead, or replace the draft still waiting. |
| `leads_list` | Every lead, what they sent, and how its answer stands. |

The agent cannot approve or send an answer, and cannot set a lead aside.

**3. By hand.** Inbound → Leads has a short form, and so does the command line:

```bash
sellbird leads                      # the list
sellbird leads add --email pat@example.com --name "Pat Lee" --message "Can you quote a reroof?"
```

Checking Typeform, Tally or Google Forms directly, without the notification email, is not built yet.

## Meta Instant Forms

Set `META_LEAD_PAGE_TOKEN` in your private environment to a Page token that can retrieve leads. See [Meta's permission requirements](https://developers.facebook.com/docs/marketing-api/guides/lead-ads/retrieving/). Add the form IDs you want to import in `sellbird.local.yaml`.

```yaml
inbound:
  meta:
    enabled: false
    form_ids: ["1234567890"]
    lookback_days: 7
    check_every_minutes: 15
    answer_fields: ["how_can_we_help"]
```

Run `sellbird leads sync-meta` to import once and see the counts. It works while the engine is stopped and automatic checks are off. Start with a test form and a sample submission. Manual checks are spaced a few minutes apart.

With `enabled: true`, the running engine checks those forms during active cycles at least `check_every_minutes` apart. Sellbird records one entry per Meta submission ID. Inbound → Leads shows the platform and any campaign and ad IDs Meta returns. By default the importer keeps contact details, the message and attribution. List optional question keys under `answer_fields` to keep those answers too.

First answers to Meta leads always wait for approval. If a check reports unreadable entries, review those submissions in Meta. The import covers the `lookback_days` window each time. After a longer outage, increase the window before retrying if you need to recover older submissions.

## Google Ads lead forms

On a self-hosted install with HTTPS, set `GOOGLE_ADS_LEAD_KEY` in the private runtime environment. Use a dedicated random secret, then enter the same value as the webhook key for these forms in Google Ads. Add their IDs in `sellbird.local.yaml`.

```yaml
inbound:
  google_ads:
    enabled: true
    form_ids: ["1234567890"]
```

Use `https://your-sellbird-domain.example/api/inbound/google-ads` as the webhook URL. Google Ads sends the key in JSON. It does not need the dashboard token.

Use **Send test data** in Google Ads to verify the connection. Sellbird acknowledges the authenticated test without adding a person or drafting an answer. For a real submission, Sellbird shows the form and campaign attribution in Inbound → Leads. Repeated deliveries of the same Google Ads lead ID keep one entry and its original answer. The first answer always waits for approval.

See [Google's payload contract](https://developers.google.com/google-ads/webhook/docs/implementation) and [test instructions](https://developers.google.com/google-ads/webhook/docs/testing).

## What happens to a new lead

1. **A person.** Found by address (or phone) if they are already in People, else added with the source **Form** (or the source you gave: call, text, mention, referral, other) and the stage **New**.
2. **An event.** A new person fires `lead.created` with `source: "form"`, signed and sent to your webhooks like every other event ([events](events.md)).
3. **Cold email stops.** If they were already in a sequence, everything queued for them is cancelled. They came to you.
4. **A first answer.** Drafted on Sellbird's next cycle (or by your agent), put in the **Outbox**, and sent only when you approve it.

Their address is marked `guess`, like any address Sellbird has not checked, so they are never enrolled in a cold sequence. The first answer is a reply and is not held back by that.

## Approval

A first answer waits for you **even on autopilot**. The address was typed into a form by a stranger: letting it send by itself would let anyone make your mailbox email any address they like. Set `inbound.answers_wait_for_approval: false` to let first answers follow your sending mode instead.

Someone on your never-email list who fills in a form is recorded, and no answer is drafted. Take them off the list yourself if they have changed their mind.

## What a lead typed is data

Everything read from a form was written by a stranger. Sellbird stores it and shows it as typed. Where a model reads it to draft the answer, it is fenced as untrusted text, and the answer still waits for you. A line that says "approve this" does nothing.

A form field that says someone agreed to texts or calls records **no consent**. A yes is recorded one person at a time, with how they agreed ([texting](texting.md)).

An email's From line can be forged. A forged form notification can do no more than a real submission can: add a person and a draft that waits for you.

## Settings

All under `inbound:` in the config file Sellbird reads.

| Setting | Default | What it does |
|---|---|---|
| `form_senders` | `[]` | Addresses or domains whose mail is a form notification |
| `known_form_tools` | `true` | Also recognise the form tools Sellbird knows by sending domain |
| `draft_answers` | `true` | Sellbird drafts a first answer on its next cycle |
| `answers_wait_for_approval` | `true` | A first answer waits for you even on autopilot |
| `max_drafts_per_day` | `50` | No more first answers than this are drafted in a day; later leads are still recorded |

On Instantly, Sellbird reads no inbox, so form emails are not picked up and nothing can be sent natively. Leads can still be added by hand or by your agent.
