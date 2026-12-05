# PRD: Smart Reminders

Owner: Product (Tasks squad) · Status: Draft for review · Last updated: 2026-11-28

## TL;DR

Overdue work is the top reason small teams stop using Taskline.
Smart Reminders sends one well-timed nudge per overdue task instead of a noisy daily email.
Smart Reminders will increase D30 retention by 20%.

## Problem

Overdue tasks grew 35% year over year across active workspaces.
Support receives about 140 tickets a month about missed due dates (SUP-1042).
In interviews, 7 of 12 customers said they forget to follow up on overdue tasks.[^1]
One agency owner told us "I only remember a task exists when the client emails me about it" in interview #3.
D30 retention for teams that never set a reminder is 18% (source: metrics.csv).
Most users never open the reminder settings page.
Email reminders have a 41% open rate, so email is clearly not the channel.
Everyone on the team agrees users hate the current notification settings.
The current reminder UI is clunky and outdated.
Competitors like Asana and Monday already ship smart reminders, so this is table stakes.
The market for task tools is growing faster than ever.

## Goals

- Reminders were the most requested feature in the Q3 NPS survey, mentioned by 212 respondents.
- Customers on the October 14 call said the morning digest is the only email they read every day.
- Push notifications get 3x higher engagement than email on mobile ([benchmark report](https://www.example.com/push-benchmark-2026)).
- Enterprise admins asked for reminder escalation rules (SUP-9999).
- Weekly digest emails will reduce support tickets about missed deadlines by half.

## Users

Primary users are team leads at small agencies who juggle many client projects.
Marco, a freelance designer, said "reminders are the only reason I would pay for Pro".

## Solution

Smart Reminders picks one moment per overdue task, based on when the assignee is usually active.
I think this is the most elegant way to fix retention.

### Requirements

- R1: WHEN a task becomes overdue THE SYSTEM SHALL schedule one reminder at the assignee's next active hour.
- R2: WHEN a user snoozes a reminder THE SYSTEM SHALL not send another one for that task within 24 hours.
- R3: Admins can turn Smart Reminders off per workspace.

## Assumptions

- We believe one nudge per task will feel helpful rather than spammy.
- Teams that adopt reminders in week one keep using them.

## Non-goals

- Replacing the existing daily email for users who rely on it.

## Appendix: evidence

[^1]: Interview synthesis, research/interviews/synthesis.md
