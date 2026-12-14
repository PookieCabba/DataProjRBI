# RAG Answer Evaluation Report

- **Model**: `gemini-3.5-flash-lite`
- **Questions run**: 11

## Q2: What is the minimum transaction threshold that triggers Customer Due Diligence for a walk-in customer?
- **Expected answer**: An occasional transaction equal to or exceeding ₹50,000 (single or connected) or any international money transfer triggers CIP/CDD.
- **Expected paras**: `['5(2)(v)', '21(2)', '21(5)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the minimum transaction threshold that triggers customer identification and Customer Due Diligence for a walk-in (non-account-based) customer is an amount equal to or exceeding ₹50,000, whether conducted as a single transaction or several transactions that appear to be connected.
- **Citations**: Para 21 (p. 24), Para 5(2)(v) (p. 11)
- **Unverified citations**: (none)

## Q3: How long must a bank preserve customer identification and transaction records?
- **Expected answer**: At least 5 years from the transaction date for transaction records and at least 5 years after the business relationship ends for identification/address records.
- **Expected paras**: `['50(1)', '50(2)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), a bank must preserve records pertaining to customer identification and addresses for at least five years after the business relationship has ended [Para 50(2), p. 53], and maintain all necessary records of domestic and international transactions for at least five years from the date of the transaction [Para 50(1), p. 53].
- **Citations**: Para 50(1) (p. 53), Para 50(2) (p. 53)
- **Unverified citations**: (none)

## Q4: Are accounts opened via non-face-to-face Aadhaar OTP e-KYC allowed to operate indefinitely without full KYC?
- **Expected answer**: No; they cannot operate beyond 1 year unless full CDD (Para 23) or V-CIP (Paras 26-27) is completed, failing which deposit accounts must be closed immediately.
- **Expected paras**: `['25(6)', '25(7)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): As per the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), banks are not allowed to let accounts (both deposit and borrowal) opened using Aadhaar OTP based e-KYC in non-face-to-face mode operate for more than one year unless identification is carried out as per paragraph 23 or via V-CIP (paragraphs 26 and 27). If the CDD procedure is not completed within a year, the bank must immediately close deposit accounts and allow no further debits in borrowal accounts.
- **Citations**: Para 25(6) (p. 31), Para 25(7) (p. 31)
- **Unverified citations**: (none)

## Q5: Within how many days must a bank upload a new customer's KYC records to CKYCR?
- **Expected answer**: Within 10 days of commencing an account-based relationship.
- **Expected paras**: `['65(2)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the bank must capture customer's KYC records and upload them onto CKYCR within 10 days of commencing an account-based relationship with the customer.
- **Citations**: Para 65(2) (p. 60-61)
- **Unverified citations**: (none)

## Q6: What ownership thresholds define a Beneficial Owner for a company versus an unincorporated association?
- **Expected answer**: More than 10% of shares/capital/profits for companies vs. more than 15% of property/capital/profits for unincorporated associations or body of individuals.
- **Expected paras**: `['5(1)(iv)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), for a company, a beneficial owner is a natural person who has a controlling ownership interest, which is defined as ownership of or entitlement to more than 10 percent of the shares, capital, or profits of the company [Para 5(1)(iv)(a), p. 5]. For an unincorporated association or body of individuals, a beneficial owner is a natural person who has ownership of or entitlement to more than 15 percent of the property, capital, or profits of the association or body [Para 5(1)(iv)(c), p. 5-6].
- **Citations**: Para 5(1)(iv) (p. 5-6)
- **Unverified citations**: (none)

## Q7: What happens when an account was opened for a minor and the customer becomes a major?
- **Expected answer**: The bank must obtain fresh photographs upon the minor becoming a major, ensure CDD documents meet current standards, and carry out fresh KYC wherever required.
- **Expected paras**: `['42(3)(v)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), when an account was opened for a minor and the customer becomes a major, the bank must obtain fresh photographs and ensure that Customer Due Diligence (CDD) documents according to current CDD standards are available. Additionally, the bank may carry out a fresh KYC of such customers wherever required [Para 42(3)(v), p. 43-44].
- **Citations**: Para 42(3)(v) (p. 43-44)
- **Unverified citations**: (none)

## Q8: How many advance intimations and post-due-date reminders must a bank send for periodic KYC updation?
- **Expected answer**: At least three advance intimations (including at least one by letter) before the due date, and at least three reminders (including at least one by letter) after the due date.
- **Expected paras**: `['42(7)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), prior to the due date of periodic KYC updation, the bank must give at least three advance intimations (including at least one by letter) [Para 42(7), p. 45-46]. Subsequent to the due date, the bank must give at least three reminders (including at least one by letter) to customers who have still not complied [Para 42(7), p. 45-46].
- **Citations**: Para 42(7) (p. 45-46)
- **Unverified citations**: (none)

## Q9: What are the balance and credit caps on a Small Account?
- **Expected answer**: Maximum balance of ₹50,000 at any point, annual aggregate credits of ₹1,00,000, and monthly aggregate withdrawals/transfers of ₹10,000.
- **Expected paras**: `['28(1)', '28(2)', '28(3)', '28']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), a 'Small Account' is subject to the following limitations: the balance at any point of time must not exceed ₹50,000 (though this limit is not considered for deposits made through Government grants, welfare benefits, and payment against procurements), and the aggregate of all credits in a financial year must not exceed Rupees One Lakh.
- **Citations**: Para 28(1) (p. 36), Para 28(3) (p. 36)
- **Unverified citations**: (none)

## Q10: Can banks debit-freeze a customer's account merely because it filed an STR with FIU-IND?
- **Expected answer**: No; Para 54 prohibits restricting account operations merely because an STR was filed, though a debit hold may be placed under Para 68 SOP for a highly suspicious transaction/account with senior approval and 7-day customer notice.
- **Expected paras**: `['54', '68(2)', '68(3)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), banks shall not put any restriction on operations in the accounts merely on the basis of the Suspicious Transaction Report (STR) filed [Para 54, p. 55]. However, on the identification of a highly suspicious transaction or account through various means, the bank may place a debit hold based on a high degree of suspicion with approval at an appropriately higher level [Para 68(2), p. 64].
- **Citations**: Para 54 (p. 55), Para 68(2) (p. 64)
- **Unverified citations**: (none)

## Q12: Under what conditions can a bank rely on CKYCR records instead of re-verifying identity, and which institution bears responsibility for identity verification?
- **Expected answer**: Under Para 23 proviso (v) and Para 65(10), the bank downloads records via KYC Identifier without re-collecting documents unless data changed, is incomplete/expired, or EDD is needed; the RE that last uploaded/updated the CKYCR record remains responsible for identity/address verification.
- **Expected paras**: `['23', '65(10)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), a bank can retrieve a KYC Identifier to obtain KYC records online from the CKYCR and is not required to re-verify identity or address provided the KYC records downloaded from CKYCR are current and compliant with the PML Act, 2002 / PML Rules, 2005 [Para 65(10), p. 62-63]. Re-verification or submission of additional documents is required only if there is a change in customer information, the retrieved record is incomplete or not per current norms, the validity period of downloaded documents has lapsed, or the bank considers it necessary for verification, enhanced due diligence, or risk profiling [Para 65(10), p. 62-63]. The Regulated Entity (RE) that has last uploaded or updated the customer’s KYC records in the CKYCR is responsible for verifying the identity and/or address of the customer [Para 65(10), p. 62-63].
- **Citations**: Para 65(10) (p. 62-63)
- **Unverified citations**: (none)

## Q13: How do the rules treat non-face-to-face onboarding via V-CIP versus non-face-to-face onboarding without V-CIP (e.g., CKYCR/DigiLocker)?
- **Expected answer**: Compliant V-CIP is treated on par with face-to-face CIP, whereas non-V-CIP non-face-to-face accounts (outside Para 25 OTP e-KYC) must be categorized as high-risk with enhanced monitoring, positive address confirmation before operations, and first credit from an existing KYC-complied account.
- **Expected paras**: `['5(2)(xvi)', '44(1)', '44(2)', '44(3)', '44(6)', '44']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), banks must offer Video-based Customer Identification Process (V-CIP) as the first option to customers for remote onboarding [Para 44(1), p. 46]. The rules treat V-CIP processes that comply with prescribed standards and procedures on par with face-to-face Customer Identification Process (CIP) [Para 5(2)(xvi), p. 14; Para 44(1), p. 46]. In contrast, for non-face-to-face customer onboarding other than via V-CIP (using digital channels like CKYCR, DigiLocker, etc., or non-digital modes), banks must undertake specific Enhanced Due Diligence (EDD) measures [Para 44, p. 46-47]. These EDD measures include prohibiting the linking of alternate mobile numbers post CDD, verifying the current address through positive confirmation, obtaining and verifying the customer's PAN, ensuring the first transaction is a credit from the customer's existing KYC-compliant bank account, and categorizing these customers as high-risk subject to enhanced monitoring until their identity is verified face-to-face or via V-CIP [Para 44(2)-(6), p. 47].
- **Citations**: Para 5(2)(xvi) (p. 14), Para 44 (p. 46-47)
- **Unverified citations**: (none)
