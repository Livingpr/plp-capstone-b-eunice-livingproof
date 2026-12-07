# Project Brief: TrustLock Escrow Pilot Review

**Track:** B (Fintech and Mobile Money) | **Analyst:** EUNICE LIVINGPROOF | **Cohort:** 1MILDEVS

## Stakeholder
Head of Product at TrustLock, a Nairobi start-up building a Bitcoin-based escrow platform for freelancers and their clients. The Head of Product presents my findings at the end-of-pilot review.

## Business question
Where do pilot users succeed and fail, and where should limited money and engineering time go before a limited mainnet beta?

## Decisions this informs
1. Which acquisition channels to scale.
2. Which funnel problems to fix first.
3. Whether to roll out the delivery-reminder feature to all users.
4. How to adjust fees before the beta.

## Analytical questions
1. **Activation.** What share of new users fund their first deal within 14 days, how long does it take, and which channels and roles produce them?
2. **Funnel.** What percentage of created deals reach funded, accepted, delivered and approved? Which step loses the most?
3. **Payment speed.** What is the median time from delivery to release, and the share paid within 48 hours? Does the delivery reminder help (lift with a 95% confidence interval)?
4. **Retention.** What percentage of users complete a second deal within 30 days? Where does a first-deal-month cohort table fall off?
5. **Value and fees.** How concentrated is released value (top 10% of users), how large are the RFM segments, and how heavily do fees weigh on deals under KES 2,000?

## Success criteria
- Every question ends in a defensible number with a precise definition.
- Each recommendation names an action and an estimated KES impact.
- The stakeholder can see how reliable each finding is.
- Another analyst can re-run everything from the repository.

## Data
Simulated pilot data (1 June to 30 November 2026, snapshot 1 December 2026): `users`, `deals` and `deal_events`. User IDs are salted hashes.

## Known limits
Simulated data, self-selected testers, deals still open at the snapshot, and a partly covered final cohort month.