# Claim index — Payment lifecycle

Pinned postfiatd `0085a1ff885d6a446369cf73a4430f75af22be55`.
Paths: transactors `src/xrpld/app/tx/detail/`, macros
`include/xrpl/protocol/detail/`, helpers as cited.

| Claim | Citation; harness case | Status |
|---|---|---|
| Tx type 0, delegatable, createAcct, uint256{} feature, Custom consequences (P1) | transactions.macro:46-60; Payment.h:27-62; constants_and_types | documented-only |
| AccountRoot ltACCOUNT_ROOT 0x0061 required/optional/default (P1) | ledger_entries.macro:148-173; constants_and_types | documented-only |
| Field widths UINT32/UINT256/AMOUNT/ACCOUNT/VECTOR256/PATHSET (P1) | sfields.macro:80,203,220,252,260,261,326,335,356,359 | documented-only |
| Payment flags, universal pair, payment vs MPT mask (P1,P2) | TxFlags.h:60-63,107-112; Payment.cpp:81-90; flags_mask_payment_vs_mpt | verified |
| Ledger bits dest-tag/disallow-XRP/global-freeze/deposit-auth; DisallowXRP unread in Payment (P1) | LedgerFormats.h:125-151; Payment.cpp (no lsfDisallowXRP match) | documented-only |
| Feature defaults fixDelegateV1_1 no, MPT/DEX/fixMPTDelivered DefaultNo, rest DefaultYes (P1) | features.macro:41,43,50,61,64,110,119,124; constants_and_types | documented-only |
| Consequences max XRP spend from SendMax else Amount, native only (P1) | Payment.cpp:35-48; consequences_max_xrp_spend | verified |
| getMaxSourceAmount defaults IOU cap to source-issued same currency (P1) | Payment.cpp:50-66; get_max_source_amount | verified |
| checkExtraFeatures credential/domain gates temDISABLED (P1) | Payment.cpp:68-79; check_extra_features_gates | verified |
| Generic preflight order, no sig-validated override (P1) | Transactor.h:410-435; Payment.h:42-61 | documented-only |
| Flag mask temINVALID_FLAG before specific preflight (P1,P2) | Transactor.cpp:87-93; preflight_mpt_flag_layers | verified |
| Generic preclaim order seq/prior/sign/fee/permission/preclaim (P1) | applySteps.cpp:171-234 | documented-only |
| MPT temDISABLED before MPT-paths temMALFORMED (P2) | Payment.cpp:101-107; preflight_mpt_disabled_and_paths | verified |
| Inconsistent MPT/non-MPT issue pairing temMALFORMED (P2) | Payment.cpp:121-129; preflight_inconsistent_issues | verified |
| Legal-net native cap cMaxNativeN, IOU unbounded here (P2) | Payment.cpp:136-137; STAmount.h:76,633-636; preflight_legal_net_bounds | verified |
| Destination zero temDST_NEEDED before amount signs (P2) | Payment.cpp:141-158; preflight_dst_and_amount_order | verified |
| Zero/negative Amount and SendMax temBAD_AMOUNT (P2) | Payment.cpp:147-158; preflight_zero_negative_amounts | verified |
| Bad-currency encoding either side temBAD_CURRENCY (P2) | Payment.cpp:159-163; UintTypes.cpp:133-137; preflight_bad_currency | verified |
| Self-payment temREDUNDANT, equalTokens currency/mptID only, paths exempt (P2) | Payment.cpp:164-172; Asset.h:221-236; preflight_self_payment_redundant | verified |
| XRP-direct five redundancies, distinct codes, fixed order (P2) | Payment.cpp:173-209; preflight_xrp_direct_redundancies | verified |
| MPT limit-quality/no-ripple-direct mask temINVALID_FLAG, preflight codes unreachable generically (P2) | TxFlags.h:112; Payment.cpp:194-209; preflight_mpt_flag_layers | verified |
| DeliverMin without partial temBAD_AMOUNT (P2) | Payment.cpp:211-219; preflight_delivermin_without_partial | verified |
| DeliverMin zero/asset/above-Amount bounds, equal passes (P2) | Payment.cpp:221-244; preflight_delivermin_bounds | verified |
| Preflight branch order seams (P2) | Payment.cpp:92-251; preflight_branch_order | verified |
| Credential fields empty/>8/duplicate temMALFORMED, last (P2) | Payment.cpp:246-248; CredentialHelpers.cpp:125-149; preflight_credentials_fields | verified |
| Delegate absent/missing/whole-tx permission (P3) | Payment.cpp:253-267; check_permission_delegate_basic | verified |
| Granular PaymentMint/PaymentBurn issuer shapes (P3) | Payment.cpp:299-308; check_permission_granular_mint_burn | verified |
| fixDelegateV1_1 cross-currency SendMax refused, MPT mint allowed (P3) | Payment.cpp:275-291; check_permission_fix_delegate | verified |
| Delegated MPT without fix tefEXCEPTION (P3) | Payment.cpp:293-297; check_permission_mpt_tef_exception | verified |
| Nonexistent dst IOU/MPT tecNO_DST, below base reserve tecNO_DST_INSUF_XRP, equal passes (P4) | Payment.cpp:326-362; Fees.h:49-53; preclaim_nonexistent_dst | verified |
| Partial account creation open-ledger telNO_DST_PARTIAL, closed falls through (P4) | Payment.cpp:338-348; preclaim_partial_create_account | verified |
| RequireDestTag tecDST_TAG_NEEDED, skipped for new account (P4) | Payment.cpp:363-376; preclaim_require_dest_tag | verified |
| Path count >6 or length >8 telBAD_PATH_COUNT, open ripple only (P4) | Payment.cpp:379-390; Payment.h:30-33; preclaim_path_count_bounds | verified |
| Credentials valid then domain src/dst tecNO_PERMISSION order (P4) | Payment.cpp:392-406; CredentialHelpers.cpp:155-193; preclaim_credentials_and_domain | verified |
| Destination creation seqno deletable vs 1, before funds tests (P5) | Payment.cpp:437-456; direct_xrp_success_balance_password | verified |
| Direct XRP reserve prior < amount + max(reserve, fee) tecUNFUNDED_PAYMENT (P5) | Payment.cpp:633-659; direct_xrp_reserve_unfunded | verified |
| Pseudo-account tecNO_PERMISSION after unfunded (P5) | Payment.cpp:661-667; direct_xrp_pseudo_and_deposit_order | verified |
| Direct XRP deposit-auth small-payment anti-wedge exception, strict bounds (P5) | Payment.cpp:671-708; CredentialHelpers.cpp:360-394; direct_xrp_deposit_auth_small_exception | verified |
| Direct XRP balances and PasswordSpent clearing (P5) | Payment.cpp:710-719; direct_xrp_success_balance_password | verified |
| Ripple deposit-auth gate with/without DepositPreauth (P6) | Payment.cpp:458-494; ripple_deposit_auth_gate | verified |
| Engine inputs partial/default-paths/limit-quality bound (P6) | Payment.cpp:496-521; RippleCalc.cpp:74-96; ripple_inputs_limit_quality | verified |
| Partial shortfall success, no-partial tecPATH_PARTIAL, zero tecPATH_DRY, over tefEXCEPTION; SendMax below Amount unchecked in preflight (P6) | StrandFlow.h:871-905; Payment.cpp:92-251; ripple_partial_delivered | verified |
| DeliverMin conversion and ter-to-tecPATH_DRY rewrite, delivered recording (P6) | Payment.cpp:523-541; ApplyContext.h:102-107; ripple_delivermin_and_retry_mapping | verified |
| Freeze global/line/deep terNO_LINE, no-ripple terNO_RIPPLE, issuer exempt (P6) | StepChecks.h:32-113; View.cpp:3377-3405; ripple_freeze_and_no_ripple | verified |
| Clawback capability enforced in Clawback, unread in Payment (P6) | Clawback.cpp:116-120; Payment.cpp (no match) | documented-only |
| MPT auth/canTransfer/deposit order, deposit call ungated (P7) | Payment.cpp:543-569; View.cpp:3160-3253,3357-3375; mpt_auth_cantransfer_deposit_order | verified |
| MPT freeze/rate holder-to-holder only, issuer sides bypass (P7) | Payment.cpp:571-587; View.cpp:284-303; mpt_freeze_holder_vs_issuer | verified |
| MPT rate required, partial cap/divide, DeliverMin tecPATH_PARTIAL (P7) | Payment.cpp:589-607; mpt_transfer_rate_partial | verified |
| MPT delivered override only under fixMPTDeliveredAmount (P7) | Payment.cpp:609-622; mpt_delivered_amount_fix_gate | verified |
| MPT accountSend insufficient/dry rewritten tecPATH_PARTIAL (P7) | Payment.cpp:623-626; View.cpp:2769-2792,2809-2828; mpt_accountsend_result_mapping | verified |
| Delete destination no-create/dest-tag/deposit-auth mirror (P8) | DeleteAccount.cpp:231-270; delete_destination_interaction | verified |
| Exact TER values (P8) | TER.h:54,58,87,89,90,99,100,101,102,103,109,111,112,114,172,173,219,224,244,282,285,290,291,294,300,301,305,309,310,314,325,326,358,359,364; exact_result_codes | documented-only |
| Constants digest full SHA-256 | harness/model.py; constants_canonical_sha256_full | verified |
