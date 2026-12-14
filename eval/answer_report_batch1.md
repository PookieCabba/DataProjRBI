# RAG Answer Evaluation Report

- **Model**: `gemini-3.5-flash-lite`
- **Questions run**: 12

## Q16: How often do banks need to do re-KYC for high, medium, and low risk accounts?
- **Expected answer**: Every 2 years for high-risk, 8 years for medium-risk, and 10 years for low-risk customers.
- **Expected paras**: `['42(1)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the bank must carry out periodic updation of KYC at least once in every two years for high-risk customers, once in every eight years for medium-risk customers, and once in every 10 years for low-risk customers from the date of account opening or the last KYC updation [Para 42(1), p. 42].
- **Citations**: Para 42(1) (p. 42)
- **Unverified citations**: (none)

## Q17: What's the rupee limit where a walk-in customer needs full CDD?
- **Expected answer**: Transactions equal to or exceeding ₹50,000 (single or connected) or any international money transfer.
- **Expected paras**: `['21(5)']` (answerable=True)
- **Model answer** (coverage=none, supported=False, reason=llm_says_none): The provided excerpts from the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026) do not specify a rupee limit where a walk-in customer needs full CDD.
- **Citations**: (none)
- **Unverified citations**: (none)

## Q18: How many years must a bank keep customer ID and transaction records?
- **Expected answer**: At least 5 years from the transaction date and 5 years after the business relationship ends.
- **Expected paras**: `['50(1)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the bank must preserve records pertaining to customer identification and addresses for at least five years after the business relationship has ended [Para 50(2), p. 53], and maintain all necessary transaction records between the bank and the customer for at least five years from the date of the transaction [Para 50(1), p. 53].
- **Citations**: Para 50(1) (p. 53), Para 50(2) (p. 53)
- **Unverified citations**: (none)

## Q19: What's the deadline for uploading a new customer's KYC data to CKYCR?
- **Expected answer**: Within 10 days of commencing an account-based relationship.
- **Expected paras**: `['65(2)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the bank must capture and upload a customer's KYC records onto CKYCR within 10 days of starting an account-based relationship [Para 65(2), p. 60-61].
- **Citations**: Para 65(2) (p. 60-61)
- **Unverified citations**: (none)

## Q20: What % ownership makes someone a BO in a company vs an unincorporated association?
- **Expected answer**: More than 10% for companies vs more than 15% for unincorporated associations.
- **Expected paras**: `['5(1)(iv)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), a beneficial owner (BO) in a company is a natural person who has a controlling ownership interest of more than 10 percent of the shares, capital, or profits [Para 5(1)(iv), p. 5-6]. In contrast, for an unincorporated association or body of individuals, a beneficial owner is a natural person who has ownership of or entitlement to more than 15 percent of the property, capital, or profits [Para 5(1)(iv), p. 5-6].
- **Citations**: Para 5(1)(iv) (p. 5-6)
- **Unverified citations**: (none)

## Q21: What KYC steps are needed when a minor account holder turns 18?
- **Expected answer**: Obtain fresh photographs, ensure CDD documents meet current standards, and do fresh KYC if required.
- **Expected paras**: `['42(3)(v)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), when a minor account holder becomes a major, the bank must obtain fresh photographs and ensure that CDD documents meeting current CDD standards are available. Additionally, the bank may carry out fresh KYC of such customers wherever required [Para 42(3)(v), p. 43-44].
- **Citations**: Para 42(3)(v) (p. 43-44)
- **Unverified citations**: (none)

## Q22: How many notices before and reminders after the re-KYC due date must banks send?
- **Expected answer**: At least 3 advance intimations before the due date and at least 3 reminders after (each including at least 1 letter).
- **Expected paras**: `['42(7)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), prior to the due date of periodic updation of KYC, the bank must give at least three advance intimations (including at least one by letter) [Para 42(7), p. 45-46]. Subsequent to the due date, the bank must give at least three reminders (including at least one by letter) to customers who have not yet complied [Para 42(7), p. 45-46].
- **Citations**: Para 42(7) (p. 45-46)
- **Unverified citations**: (none)

## Q23: What are the balance, annual credit, and monthly withdrawal caps on a Small Account?
- **Expected answer**: Max balance ₹50,000, annual credits ₹1,00,000, monthly withdrawals/transfers ₹10,000.
- **Expected paras**: `['28']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), the limitations on a Small Account are as follows: the balance at any point of time shall not exceed ₹50,000 [Para 28(3), p. 36], the aggregate of all credits in a financial year shall not exceed Rupees One Lakh [Para 28(1), p. 36], and the aggregate of all withdrawals and transfers in a month shall not exceed ₹10,000 [Para 28(2), p. 36].
- **Citations**: Para 28(3) (p. 36), Para 28(1) (p. 36), Para 28(2) (p. 36)
- **Unverified citations**: (none)

## Q24: Can a bank freeze an account just for filing an STR, or when can it put a debit hold?
- **Expected answer**: No restriction merely for filing an STR; a debit hold applies under the highly suspicious transaction/account SOP with senior approval.
- **Expected paras**: `['54', '68(2)']` (answerable=True)
- **Model answer** (coverage=partial, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), a bank may place a debit hold on a transaction amount or account when it identifies a highly suspicious transaction or account through technological solutions, its transaction monitoring system, early warning system, internal policy, or any other means [Para 68(2), p. 64]. The bank's internal policy must ensure that the debit hold is applied based on a high degree of suspicion that the transaction or account is related to an offence specified in the Schedule to the Act, a financial fraud, or terrorist financing, with approval at an appropriately higher level, while avoiding mechanical application of hold at the account level [Para 68(2), p. 64]. The provided excerpts do not explicitly state whether a bank can freeze an account just for filing an STR.
- **Citations**: Para 68(2) (p. 64)
- **Unverified citations**: (none)

## Q25: How long do customers have to submit an updated OVD at onboarding vs positive confirmation during re-KYC address change?
- **Expected answer**: 3 months for current-address OVD at onboarding vs 2 months for positive confirmation during periodic updation.
- **Expected paras**: `['5(1)(xiv)', '42(3)(ii)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), when a customer furnishes an OVD that does not have an updated address at onboarding, they must submit an OVD with the current address within a period of three months [Para 5(1)(xiv), p. 8-9]. For an address change during periodic KYC updation for individuals, the bank verifies the declared address through positive confirmation within two months [Para 42(3)(ii), p. 42-43].
- **Citations**: Para 5(1)(xiv) (p. 8-9), Para 42(3)(ii) (p. 42-43)
- **Unverified citations**: (none)

## Q26: When can a bank download CKYCR records instead of collecting fresh docs, and who is responsible for verifying identity?
- **Expected answer**: Download via KYC Identifier unless data changed, is incomplete/expired, or EDD is needed; the last uploading RE remains responsible for identity/address verification.
- **Expected paras**: `['23', '65(10)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), a bank can seek the KYC Identifier or retrieve it from CKYCR to obtain records online without requiring the customer to submit fresh KYC records, information, or additional identification documents, unless: (i) there is a change in the customer's information; (ii) the retrieved record is incomplete or not as per current KYC norms; (iii) the validity period of downloaded documents has lapsed; or (iv) the bank considers it necessary for verification, enhanced due diligence, or risk profiling [Para 65(10), p. 62-63]. 

Regarding verification responsibility, the RE that has last uploaded or updated the customer’s KYC records in CKYCR is responsible for verifying the identity and/or address [Para 65(10) Explanation, p. 63]. A bank downloading and relying on these records is not required to re-verify authenticity provided they are current and compliant, but remains responsible for all other aspects of the CDD procedure [Para 65(10) Explanation, p. 63].
- **Citations**: Para 65(10) (p. 62-63)
- **Unverified citations**: (none)

## Q27: How is V-CIP treated compared to non-V-CIP non-face-to-face onboarding?
- **Expected answer**: Compliant V-CIP is on par with face-to-face CIP; non-V-CIP non-face-to-face onboarding is high-risk with enhanced monitoring.
- **Expected paras**: `['5(2)(xvi)', '44(1)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), banks that provide V-CIP must offer it as the first option for remote customer onboarding [Para 44(1), p. 46]. Processes complying with prescribed V-CIP standards are treated on par with face-to-face CIP [Para 44(1), p. 46; Para 5(2)(xvi), p. 14]. In contrast, non-face-to-face customer onboarding (other than those using paragraph 25) requires enhanced due diligence (EDD) measures, such as prohibiting the linking of alternate mobile numbers post CDD, verifying current address through positive confirmation, verifying PAN, requiring the first transaction to be a credit from an existing KYC-compliant account, and categorizing such customers as high-risk subject to enhanced monitoring until their identity is verified face-to-face or via V-CIP [Para 44, p. 46-47].
- **Citations**: Para 44 (p. 46-47), Para 5(2)(xvi) (p. 14)
- **Unverified citations**: (none)
