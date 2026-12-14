# RAG Answer Evaluation Report

- **Model**: `gemini-3.5-flash-lite`
- **Questions run**: 2

## Q13: How do the rules treat non-face-to-face onboarding via V-CIP versus non-face-to-face onboarding without V-CIP (e.g., CKYCR/DigiLocker)?
- **Expected answer**: Compliant V-CIP is treated on par with face-to-face CIP, whereas non-V-CIP non-face-to-face accounts (outside Para 25 OTP e-KYC) must be categorized as high-risk with enhanced monitoring, positive address confirmation before operations, and first credit from an existing KYC-complied account.
- **Expected paras**: `['5(2)(xvi)', '44(1)', '44(2)', '44(3)', '44(6)', '44']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): According to the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), V-CIP is treated on par with face-to-face CIP [Para 44(1), p. 47]. Conversely, non-face-to-face customer onboarding without V-CIP (such as through CKYCR or DigiLocker) requires Enhanced Due Diligence measures, including providing V-CIP as the first option if introduced, restricting alternate mobile numbers, verifying current address through positive confirmation, obtaining and verifying PAN, ensuring the first transaction is a credit from an existing KYC-compliant bank account, and categorising such customers as high-risk until their identity is verified in a face-to-face manner or through V-CIP [Para 44(1), p. 47], [Para 44(2), p. 47], [Para 44(3), p. 47], [Para 44(4), p. 47], [Para 44(5), p. 47], [Para 44(6), p. 47].
- **Citations**: Para 44(1) (p. 47), Para 44(2) (p. 47), Para 44(3) (p. 47), Para 44(4) (p. 47), Para 44(5) (p. 47), Para 44(6) (p. 47)
- **Unverified citations**: (none)

## Q26: When can a bank download CKYCR records instead of collecting fresh docs, and who is responsible for verifying identity?
- **Expected answer**: Download via KYC Identifier unless data changed, is incomplete/expired, or EDD is needed; the last uploading RE remains responsible for identity/address verification.
- **Expected paras**: `['23', '65(10)']` (answerable=True)
- **Model answer** (coverage=full, supported=True, reason=ok): As per the RBI Commercial Banks – Know Your Customer Directions, 2025 (Updated as on November 27, 2026), for establishing an account-based relationship, updation, periodic updation, or identity verification, a bank shall seek or retrieve the KYC Identifier and obtain KYC records online from CKYCR without requiring the customer to submit duplicate records, unless customer information has changed, the retrieved record is incomplete or not per current norms, downloaded document validity has lapsed, or the bank deems it necessary for verification, enhanced due diligence, or risk profiling [Para 65(10), p. 62-63]. The Reporting Entity (RE) that last uploaded or updated the customer's KYC records in CKYCR is responsible for verifying the identity and/or address, and any bank relying on these records is exempt from re-verifying authenticity provided they are current and PML Act/Rules compliant, though the downloading bank remains responsible for all other aspects of CDD and the Directions [Para 65(10) Explanation, p. 63].
- **Citations**: Para 65(10) (p. 62-63)
- **Unverified citations**: (none)
