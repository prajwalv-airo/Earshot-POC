"""SV-04 Complaint handling checker. FR-024 to FR-026, BR-006 to BR-008.

Match each detected complaint to case_log.csv by customer and date, then test LOG_WINDOW and
ACK_WINDOW in business days (holidays.csv). The last day of a window is compliant. Judge as of
EVALUATION_DATE, never today; a window still open then is not_yet_due. FIRST_CONTACT_EXEMPT
drops the acknowledgement for complaints resolved on the contact.
"""
