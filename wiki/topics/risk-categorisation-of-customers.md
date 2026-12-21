---
title: Risk Categorisation of Customers
type: topic
summary: Risk-based framework requiring banks to classify customers as low, medium, or high risk using defined risk parameters, keep classifications confidential, and optionally use FATF/IBA guidance.
sources:
  - Para 20
related:
  - data/definitions.md
  - sources/chapter-iv-risk-management.md
  - topics/periodic-kyc-updation.md
  - topics/ongoing-transaction-monitoring.md
  - topics/periodic-kyc-due-notices.md
  - topics/non-face-to-face-edd.md
  - topics/tipping-off-and-str-escalation.md
updated: 2026-12-21
---

# Risk Categorisation of Customers

## Overview

For risk management, commercial banks must adopt a risk-based approach that categorises customers into low, medium, and high-risk categories based on the bank's assessment and risk perception [Para 20, p. 23].

## Key Provisions

- **Three risk categories:** The bank must categorise customers into low, medium, and high-risk categories based on its assessment and risk perception [Para 20, p. 23].
- **Broad principles:** The bank may lay down broad principles for the risk categorisation of customers [Para 20, p. 23].
- **Assessment parameters:** The bank must undertake risk categorisation based on parameters such as [Para 20, p. 23]:
  - Customer's identity, including the ability to confirm identity documents through online or other services offered by issuing authorities [Para 20, p. 23].
  - Social and financial status [Para 20, p. 23].
  - Nature of business activity, and information about the customer's business and its location [Para 20, p. 23].
  - Geographical risk covering customers as well as transactions [Para 20, p. 23].
  - Type of products/services offered and delivery channel used to deliver them [Para 20, p. 23].
  - Types of transactions undertaken, such as cash, cheque/monetary instruments, wire transfers, and forex transactions [Para 20, p. 23].
- **Confidentiality:** The bank must keep the risk categorisation of a customer and the specific reasons for it confidential and must not reveal them to the customer to avoid tipping off [Para 20, p. 23].

## Governance & Documentation

- **Non-intrusive information in KYC policy:** The bank collects various other non-intrusive information from different categories of customers relating to perceived risk and specifies the same in its KYC policy [Para 20, p. 23].
- **External reference sources:** The bank may also use the FATF Public Statement, reports and guidance notes on KYC/AML issued by the Indian Banks Association (IBA), and other agencies in its risk assessment [Para 20, p. 23].

## Data mapping

- `RISK_CATEGORY`: Stores the customer's KYC risk tier (`L` = low, `M` = medium, `H` = high), directly corresponding to the requirement to categorise customers into low, medium, and high-risk categories and keep the categorisation confidential from the customer [Para 20, p. 23].
- `COM_AREA_PINCODE`: Relates to customer location / geographical information considered under geographical risk and location parameters during risk categorisation [Para 20, p. 23].

## Sources

- [Para 20, p. 23] — Chapter IV – Risk Management (`chunk_0075`).
