"""AG-01 Claims accuracy checker. FR-013 to FR-018, BR-004, BR-005.

Fetches the terms in force (earshot.terms.terms_in_force, with the date already set) and,
for eligibility claims, the customer's account record. No clause means unverifiable, which
goes to the QA analyst and creates no exception. Not built yet.
"""
