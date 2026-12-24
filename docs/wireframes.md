# Wireframes

Layouts for the doctor and patient screens in Phases 1-4. All names are fictional.

## Patient

**Consent (once, before the first chat)**
```
+--------------------------------------------+
| Before you start                           |
| • RAAHAT is an AI, not your psychologist.  |
| • No one monitors this chat live.          |
| • Dr. Meera can see summaries, risk flags  |
|   and your full chat.                      |
| • In a crisis, Dr. Meera and your chosen   |
|   emergency contact are alerted.           |
| Emergency contact (optional) [___________] |
| [ ] I understand and agree                 |
|              [Not now]  [Start chatting]   |
+--------------------------------------------+
```

**Chat** (phone first)
```
+--------------------------------------------+
| RAAHAT · राहत     [My plan] [Get help now] |
|--------------------------------------------|
| Based on your plan with Dr. Meera          |
|                        [ I feel panicky ]  |
| [ Let's try the five-things exercise... ]  |
|                        [ Change my dose? ] |
| [ I can't advise on medication.            |
|   (Save this question for Dr. Meera) ]     |
|--------------------------------------------|
| [ How are you feeling?            ] [Send] |
+--------------------------------------------+
```

**My plan:** goals, coping steps, shared materials and saved questions. Read only.

**Crisis:** the helpline card stays pinned above the chat with tap-to-call numbers. It says who has
been alerted and that no one is monitoring live.

## Doctor

**Home** (open alerts always come first)
```
+------------------------------------------------------------+
| ! CRISIS ALERT  Aarav · 2:14 AM · [Open] [Acknowledge]     |
|------------------------------------------------------------|
| Patients                                    [+ Invite]     |
| Aarav    Alert open    Last chat 2:14 AM    Next: Tue 4 PM |
| Sana     1 question    Last chat yesterday  Next: Wed 11AM |
| Raghav   No flags      Last chat 3 days ago Next: Fri 5 PM |
+------------------------------------------------------------+
```

**Patient page**
```
+------------------------------------------------------------+
| Aarav          [Summary] [Care plan] [Materials] [Chat]    |
|------------------------------------------------------------|
| Since last session: main themes, exercises tried, flags    |
| Questions saved for you: 1                                 |
+------------------------------------------------------------+
```

- **Summary** opens by default. **Chat** shows the full transcript, and each view is recorded.
- **Care plan:** goals, coping steps, triggers, things to avoid, tone, language.
  `[Save draft] [Approve and publish]`
- **Materials:** draft or approved. Reminder shown above the editor: "Your patient may see anything
  you put here. Don't paste session notes."

## Rules for every screen
- Works at 375 px wide. Status is shown in words, not colour alone.
- Alerts never include chat text outside the doctor's logged-in view.
- Deleting or withdrawing anything asks for confirmation.
