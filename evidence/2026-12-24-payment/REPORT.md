# Postfiatd Payment lifecycle: source-traced evidence

Pinned upstream: postfiatorg/postfiatd
`0085a1ff885d6a446369cf73a4430f75af22be55`. All file:line
citations below were verified by grep/direct reads on a local
checkout of that commit. Labels: [FAKTA] verified in source,
[ESTIMASI] modelled/reported number, [ANALISIS] interpretation.
Harness: `harness/model.py`, 44 cases, synthetic stdlib model;
it does not execute postfiatd code or observe any ledger.
Transactor paths below are `src/xrpld/app/tx/detail/` and macro
paths `include/xrpl/protocol/detail/` unless given in full.
Payment.cpp is 722 lines; Payment.h declares the class at
Payment.h:27-62, MaxPathSize 6 at :30, MaxPathLength 8 at
:33, ConsequencesFactory Custom at :36.

## P1. Type, entry, fields, flags, gates, generic order

[FAKTA] ttPAYMENT is type 0 (transactions.macro:46-60):
Delegation::delegatable, noPriv replaced by createAcct (the
type may create the destination account, P4/P5), and the
feature field is `uint256{}`, so there is no tx-type feature
gate; every gate below is inside the transactor branches or
checkExtraFeatures [ANALISIS]. Template fields:
sfDestination and sfAmount soeREQUIRED, sfAmount
soeMPTSupported; sfSendMax and sfDeliverMin soeOPTIONAL
soeMPTSupported; sfPaths soeDEFAULT; sfInvoiceID,
sfDestinationTag, sfCredentialIDs, sfDomainID soeOPTIONAL
(transactions.macro:51-59). sfDelegate is not in the template;
it is the generic delegate field read in checkPermission
(Payment.cpp:256).
[FAKTA] ltACCOUNT_ROOT is 0x0061 (ledger_entries.macro:
148-173): sfAccount, sfSequence, sfBalance, sfOwnerCount,
sfPreviousTxnID, sfPreviousTxnLgrSeq soeREQUIRED, the rest
soeOPTIONAL/soeDEFAULT. A Payment-created destination starts
as exactly this entry with sfAccount and sfSequence set by
doApply (Payment.cpp:444-448) [ANALISIS: P5].
[FAKTA] Field widths (sfields.macro): sfDestinationTag UINT32
:80, sfInvoiceID UINT256 :203, sfDomainID UINT256 :220,
sfAmount AMOUNT :252, sfSendMax AMOUNT :260, sfDeliverMin
AMOUNT :261, sfDestination ACCOUNT :326, sfDelegate ACCOUNT
:335, sfCredentialIDs VECTOR256 :356, sfPaths PATHSET :359.
Amount/SendMax/DeliverMin are therefore full STAmount values
(native, IOU issue, or MPT issue) whose consistency is entirely
the transactor's job (P2) [ANALISIS].
[FAKTA] Payment flags (include/xrpl/protocol/TxFlags.h):
tfFullyCanonicalSig 0x80000000 and tfInnerBatchTxn 0x40000000
form tfUniversal (:60-63); tfNoRippleDirect 0x00010000,
tfPartialPayment 0x00020000, tfLimitQuality 0x00040000
(:107-109). tfPaymentMask (:110-111) excludes the universal
pair plus those three; tfMPTPaymentMask (:112) excludes only
the universal pair plus tfPartialPayment. getFlagsMask
(Payment.cpp:81-90) returns the MPT mask when sfAmount holds
an MPTIssue, else the payment mask, so the allowed flag set
depends on the amount asset [ANALISIS: harness
flags_mask_payment_vs_mpt; the MPT consequence is in P2].
[FAKTA] Ledger bits read here (include/xrpl/protocol/
LedgerFormats.h:125-151): lsfPasswordSpent 0x00010000,
lsfRequireDestTag 0x00020000 (:126), lsfDisallowXRP
0x00080000 (:130), lsfGlobalFreeze 0x00400000 (:133),
lsfDepositAuth 0x01000000 (:136). lsfDisallowXRP is never read
in Payment.cpp at the pinned commit [ANALISIS: grep of the
file returns no match; disallowing XRP is not enforced by
this transactor].
[FAKTA] Features read by this transactor (features.macro):
fixDelegateV1_1 :41 Supported::no VoteBehavior::DefaultNo;
fixMPTDeliveredAmount :43, PermissionedDEX :50, MPTokensV1
:64, all Supported::yes VoteBehavior::DefaultNo;
Credentials :61, DeletableAccounts :110, DepositPreauth
:119, DepositAuth :124, all Supported::yes
VoteBehavior::DefaultYes. [ANALISIS] Supported/vote values
are source defaults only; activation on any live network is
not claimed here, and every gated branch below is reported
for both states. fixDelegateV1_1 is the only Supported::no
feature in the set, so its branch (P3) is the pre-amendment
behaviour until support ships.
[FAKTA] Consequences: makeTxConsequences (Payment.cpp:35-48)
computes the maximum XRP spend as sfSendMax if present else
sfAmount, counting it only when that amount is native, else
zero. [ANALISIS] An IOU payment with an XRP SendMax therefore
reports the SendMax as its XRP spend, while an XRP payment
with an IOU SendMax (a ripple payment, P6) reports zero;
harness consequences_max_xrp_spend. No blocker/normal split
exists here, unlike flag-setting transactors.
[FAKTA] getMaxSourceAmount (Payment.cpp:50-66): sfSendMax if
present; else sfAmount itself when native or MPT; else an IOU
amount with the destination currency, the source account as
issuer, and the destination mantissa/exponent. [ANALISIS] The
default source cap for an IOU payment is thus denominated in
the source's own issue of the same currency, which is what
makes the default path a direct trust-line payment; harness
get_max_source_amount.
[FAKTA] checkExtraFeatures (Payment.cpp:68-79) rejects, as
temDISABLED via the generic order, sfCredentialIDs present
without featureCredentials and sfDomainID present without
featurePermissionedDEX. It is the only extra-features
override; preflightSigValidated is not overridden
(Payment.h:42-61 lists makeTxConsequences, checkExtraFeatures,
getFlagsMask, preflight, checkPermission, preclaim, doApply).
[FAKTA] Generic order: invokePreflight (Transactor.h:410-435)
runs the tx-type feature check and checkExtraFeatures
(temDISABLED), then preflight1 with T::getFlagsMask, then the
specific preflight, then preflight2, then
preflightSigValidated. The flag-mask rejection itself is
temINVALID_FLAG in preflight0/preflight1 (Transactor.cpp:
87-93) when `tx.getFlags() & flagMask` is nonzero, before the
specific preflight runs. invoke_preclaim (applySteps.cpp:
171-234) runs checkSeqProxy, checkPriorTxAndLastLedger,
checkSign, then checkFee, checkPermission, and only then the
specific preclaim. [ANALISIS] Payment's own checks therefore
split across stages with different result classes: malformed
in preflight (P2), delegate permission as tec/tef in
checkPermission (P3), destination/path state as tec/tel in
preclaim (P4), and funds/deposit/path outcomes as tec in
doApply (P5-P7).

## P2. Preflight: validation and branch order

[FAKTA] Payment::preflight (Payment.cpp:92-251) branch order
is fixed: (1) MPT feature, (2) MPT paths, (3) inconsistent
issues, (4) legal-net, (5) destination present, (6) SendMax
positive, (7) Amount positive, (8) bad currency, (9) self
payment, (10) XRP-direct redundancies in the order SendMax,
Paths, Partial, LimitQuality, NoRippleDirect, (11) DeliverMin
checks, (12) credential fields. The first failing branch
decides the result; harness preflight_branch_order pins the
seams. checkExtraFeatures and the flag mask run before all
of it (P1).
[FAKTA] MPT amount without featureMPTokensV1 returns
temDISABLED (:101-102), tested before MPT-with-sfPaths
returns temMALFORMED (:106-107) [ANALISIS: harness
preflight_mpt_disabled_and_paths]. Inconsistent issues
(:121-129): an MPT destination whose max-source asset differs
in any component, or a non-MPT destination with an MPT
max-source, returns temMALFORMED. Because getMaxSourceAmount
defaults an MPT destination's cap to the amount itself, the
first arm needs an explicit sfSendMax in a different asset
[ANALISIS: harness preflight_inconsistent_issues].
[FAKTA] Legal-net (:136-137): isLegalNet
(include/xrpl/protocol/STAmount.h:633-636) is true for every
non-native amount and for native amounts with mantissa at
most cMaxNativeN 100000000000000000 (STAmount.h:76); either
amount failing returns temBAD_AMOUNT. There is no upper bound
check on IOU/MPT mantissas in this branch [ANALISIS: harness
preflight_legal_net_bounds].
[FAKTA] A zero destination account returns temDST_NEEDED
(:141-146), tested before the amount signs. A present
sfSendMax at or below zero returns temBAD_AMOUNT (:147-152),
tested before sfAmount at or below zero returns the same
(:153-158) [ANALISIS: harness preflight_dst_and_amount_order,
preflight_zero_negative_amounts]. Zero and negative amounts
are therefore malformed, never a no-op success.
[FAKTA] Bad currency (:159-163): src or dst currency equal to
badCurrency() 0x5852500000000000
(src/libxrpl/protocol/UintTypes.cpp:133-137, the legacy
"XRP"-as-currency encoding) returns temBAD_CURRENCY. The
comparison is currency-only, so an IOU whose currency is the
bad encoding is rejected whatever its issuer [ANALISIS:
harness preflight_bad_currency].
[FAKTA] Self-payment (:164-172): account equals destination,
equalTokens(src, dst), and no sfPaths returns temREDUNDANT.
equalTokens (include/xrpl/protocol/Asset.h:221-236) compares
currency only for IOU issues and mptID only for MPT issues, so
a self-payment between two issuers of the same currency is
still redundant, while a self-payment with paths (arbitrage)
or across currencies passes [ANALISIS: harness
preflight_self_payment_redundant].
[FAKTA] XRP-direct redundancies, where xrpDirect means both
max-source and destination are native (:134, :173-209):
sfSendMax present temBAD_SEND_XRP_MAX; sfPaths present
temBAD_SEND_XRP_PATHS (also for MPT); tfPartialPayment
temBAD_SEND_XRP_PARTIAL; tfLimitQuality
temBAD_SEND_XRP_LIMIT (also MPT); tfNoRippleDirect
temBAD_SEND_XRP_NO_DIRECT (also MPT). Each is a distinct code
for a consistent-but-redundant shape [ANALISIS: harness
preflight_xrp_direct_redundancies]. For MPT amounts the last
two codes are unreachable through the generic pipeline:
tfMPTPaymentMask does not exclude tfLimitQuality or
tfNoRippleDirect, so preflight1 rejects them as
temINVALID_FLAG before preflight runs; the temBAD_SEND_XRP_*
branches fire only when preflight is reached without the
mask [ANALISIS: harness preflight_mpt_flag_layers]. Partial
payment is the one flag an MPT payment may carry.
[FAKTA] DeliverMin (:211-244), in order: present without
tfPartialPayment returns temBAD_AMOUNT; not legal-net or at
or below zero returns temBAD_AMOUNT; asset differing from
the destination asset returns temBAD_AMOUNT; greater than
sfAmount returns temBAD_AMOUNT. DeliverMin equal to sfAmount
passes [ANALISIS: harness preflight_delivermin_without_partial,
preflight_delivermin_bounds]. DeliverMin is thus meaningless
without the partial flag, and its floor can never exceed the
requested amount.
[FAKTA] Credential fields run last (:246-248):
credentials::checkFields (src/libxrpl/ledger/
CredentialHelpers.cpp:125-149) returns temMALFORMED for an
empty sfCredentialIDs, more than maxCredentialsArraySize 8
entries (include/xrpl/protocol/Protocol.h:247), or duplicate
entries. [ANALISIS] Harness preflight_credentials_fields. No
other field is validated in preflight: sfInvoiceID and
sfDestinationTag values, path contents, and the relation
between sfSendMax and sfAmount are all unchecked here, so a
SendMax below the Amount passes preflight and is decided by
the payment engine (P6/P7) [ANALISIS: harness
ripple_partial_delivered].

## P3. checkPermission: delegate mint/burn only

[FAKTA] checkPermission (Payment.cpp:253-309): no sfDelegate
returns tesSUCCESS; a delegate with no delegate entry returns
tecNO_DELEGATE_PERMISSION (:256-264); a delegate holding the
whole-transaction permission returns tesSUCCESS (:266-267).
Otherwise only two granular permissions can authorize a
Payment, and only in mint/burn shapes.
[FAKTA] Under fixDelegateV1_1 (:275-291): an sfSendMax whose
asset differs from the sfAmount asset returns
tecNO_DELEGATE_PERMISSION before either granular test, so
cross-currency delegated payments are disallowed; then
PaymentMint with a non-XRP amount issued by the source
account, or PaymentBurn with a non-XRP amount issued by the
destination, returns tesSUCCESS; everything else returns
tecNO_DELEGATE_PERMISSION. [ANALISIS] Harness
check_permission_fix_delegate. The mint/burn tests read the
amount asset's issuer, so an MPT amount can satisfy them
under the fix.
[FAKTA] Without fixDelegateV1_1 (:293-308): an MPT amount
returns tefEXCEPTION, explicitly modelling the exception the
issue() call would have thrown; then the same PaymentMint /
PaymentBurn tests run on the IOU issue. [ANALISIS] Harness
check_permission_granular_mint_burn,
check_permission_mpt_tef_exception. A delegated ordinary
payment (XRP, or IOU issued by a third party) is therefore
never authorized by granular permissions alone, in either
feature state.

## P4. Preclaim: destination, paths, credentials, domain

[FAKTA] preclaim (Payment.cpp:311-409) first reads the
destination account. Nonexistent destination (:326-362), in
order: non-native amount (IOU or MPT) returns tecNO_DST; else
an open-ledger partial payment returns telNO_DST_PARTIAL;
else an amount below accountReserve(0) returns
tecNO_DST_INSUF_XRP. accountReserve is reserve base plus
ownerCount times increment (include/xrpl/protocol/Fees.h:
49-53), so accountReserve(0) is the base reserve alone.
[ANALISIS] Only a direct XRP payment at or above the base
reserve can create an account; exactly the base reserve
passes. The partial arm needs a non-XRP source (an IOU
SendMax funding XRP), since XRP-direct partial is already
temBAD_SEND_XRP_PARTIAL in preflight, and it is open-ledger
only: on a closed ledger the same shape falls through to the
reserve test. Harness preclaim_nonexistent_dst,
preclaim_partial_create_account.
[FAKTA] Existing destination with lsfRequireDestTag and no
sfDestinationTag returns tecDST_TAG_NEEDED (:363-376). The
test is skipped for a nonexistent destination, which cannot
have the flag [ANALISIS: harness preclaim_require_dest_tag].
Deposit authorization is not tested in preclaim at all; it
is a doApply test (P5-P7) [ANALISIS].
[FAKTA] Path count (:379-390): only when the payment is
ripple-shaped (sfPaths present, sfSendMax present, or
non-native amount) and the ledger is open, more than
MaxPathSize 6 paths or any path longer than MaxPathLength 8
returns telBAD_PATH_COUNT. [ANALISIS] On a closed ledger, or
for a direct XRP payment, oversized path sets are not
rejected here; harness preclaim_path_count_bounds. The tel
class makes both this and telNO_DST_PARTIAL local-processing
results (P8).
[FAKTA] Credentials validity (:392-395) runs next:
credentials::valid (CredentialHelpers.cpp:155-193) returns
tecBAD_CREDENTIALS for a missing credential, one whose
subject is not the source account, or one not accepted, and that error is returned
unchanged. Then sfDomainID (:397-406): source outside the
permissioned domain returns tecNO_PERMISSION, tested before
destination outside the domain returns the same. [ANALISIS]
Harness preclaim_credentials_and_domain. Preclaim tests
nothing else: no balance, reserve, freeze, or deposit-auth
test lives here.

## P5. doApply: destination creation and direct XRP

[FAKTA] doApply (Payment.cpp:411-720) peeks the destination
and, if absent, creates it before any funds or authorization
test: sfAccount set, sfSequence set to the current ledger
sequence under featureDeletableAccounts else 1, entry
inserted (:437-449); an existing destination is marked
updated (:450-456). [ANALISIS] Account creation is therefore
attempted even for payments that later fail in doApply;
whether the inserted entry survives a tec outcome is a
framework property of the apply view, not decided in this
file. Harness direct_xrp_success_balance_password pins the
sequence choice.
[FAKTA] Branch selection (:465-466): ripple when sfPaths,
sfSendMax, or a non-native amount is present and the amount
is not MPT; else MPT when the amount holds an MPTIssue; else
direct XRP, asserted native at :629. [ANALISIS] An XRP amount
with an IOU SendMax is a ripple payment, not a direct one,
and an MPT amount is never ripple even with a SendMax.
[FAKTA] Direct XRP reserve test (:633-659): a missing source
entry returns tefINTERNAL; otherwise, with reserve =
accountReserve(ownerCount) and mmm = max(reserve, fee), a
prior balance below amount + mmm returns
tecUNFUNDED_PAYMENT. Prior balance is before the fee, and
the fee may consume reserve down to the max() bound, so
exactly amount + max(reserve, fee) passes [ANALISIS: harness
direct_xrp_reserve_unfunded]. This is the only
insufficient-funds test for direct XRP; there is no separate
destination-reserve test beyond preclaim's creation minimum.
[FAKTA] Pseudo-account destination returns tecNO_PERMISSION
(:661-667), tested after the unfunded test and not
amendment-gated, per the comment that pseudo-account
discriminator writes are themselves gated. [ANALISIS] Harness
direct_xrp_pseudo_and_deposit_order.
[FAKTA] Direct XRP deposit authorization (:671-708): only
under featureDepositAuth, and only when the amount exceeds
the base reserve or the destination balance exceeds the base
reserve, verifyDepositPreauth must pass. Small payments into
a small-balance deposit-auth account are allowed without
preauthorization, the anti-wedge rule stated in the comment
(:673-690); both bounds are strict greater-than, so amount
and balance exactly at the base reserve skip the check.
verifyDepositPreauth (CredentialHelpers.cpp:360-394) itself
has no feature check: expired listed credentials return
tecEXPIRED first; then, if lsfDepositAuth is stored and src
differs from dst, a missing deposit-preauth entry returns
tecNO_PERMISSION, or the credentials authorization result
when credentials are listed; self-payment always passes.
[ANALISIS] Harness direct_xrp_deposit_auth_small_exception.
Note the direct-XRP call site does not require
featureDepositPreauth, unlike the ripple call site (P6).
[FAKTA] Success arithmetic (:710-719): source balance becomes
mSourceBalance minus amount (mSourceBalance already reflects
the fee), destination balance increases by amount, and
lsfPasswordSpent on the destination is cleared if set,
re-arming the password-change fee. tesSUCCESS is returned
with no delivered-amount override, so the delivered amount
is sfAmount by construction [ANALISIS: harness
direct_xrp_success_balance_password].

## P6. Ripple IOU payments: deposit gate, engine, delivered

[FAKTA] Deposit gate before the engine (:458-471): reqDepositAuth
is lsfDepositAuth stored and featureDepositAuth enabled.
Without featureDepositPreauth, a ripple payment to such a
destination returns tecNO_PERMISSION outright; direct XRP is
exempt from this arm because ripple is false. With both
features enabled, the ripple branch calls
verifyDepositPreauth (:478-494) and returns its error
unchanged. [ANALISIS] Harness ripple_deposit_auth_gate. With
featureDepositAuth disabled, neither arm runs and the stored
flag is ignored by this transactor.
[FAKTA] Engine inputs (:496-521): partialPaymentAllowed,
defaultPathsAllowed (not tfNoRippleDirect), and limitQuality
are passed to RippleCalc::rippleCalculate with the
max-source amount, destination amount, path set, and domain
ID, inside a PaymentSandbox that is applied to the raw view
unconditionally after the call. RippleCalc
(src/xrpld/app/paths/RippleCalc.cpp:74-96) turns limitQuality
into a Quality bound of max-source over destination only
when the flag is set and the max-source is positive, and
passes partial/default-paths through to flow
(src/xrpld/app/paths/Flow.cpp:54-210), which dispatches on
the four XRP/IOU source/destination combinations.
[ANALISIS] Harness ripple_inputs_limit_quality. tfLimitQuality
is thus a worst-exchange-rate bound derived from the two
amounts, not an independent field; tfNoRippleDirect removes
the default direct strand, leaving only supplied paths.
[FAKTA] Partial semantics in the engine
(src/xrpld/app/paths/detail/StrandFlow.h:871-905): actualOut
above requested returns tefEXCEPTION; actualOut below
requested without partial payment returns tecPATH_PARTIAL;
with partial payment, actualOut of exactly zero returns
tecPATH_DRY, and any positive shortfall succeeds. A SendMax
below the Amount therefore delivers at most the SendMax
worth, succeeding only under tfPartialPayment [ANALISIS:
harness ripple_partial_delivered].
[FAKTA] Delivered amount (:523-541): on engine success with
actualAmountOut different from sfAmount, an actual output
below sfDeliverMin converts the result to tecPATH_PARTIAL,
else ctx.deliver(actualAmountOut) records it as the metadata
DeliveredAmount (ApplyContext.h:102-107). A ter retry result
from the engine is rewritten to tecPATH_DRY so a fee is
claimed; other results pass through, including tecINTERNAL
from a flow exception (RippleCalc.cpp:116-124). [ANALISIS]
Harness ripple_delivermin_and_retry_mapping. The DeliverMin
conversion happens after the sandbox was applied, so the
tecPATH_PARTIAL outcome and the applied sandbox coexist in
this file's control flow; final ledger effects are the
framework's.
[FAKTA] Freeze interaction is per-step, not in Payment.cpp:
checkFreeze (src/xrpld/app/paths/detail/StepChecks.h:32-85)
returns terNO_LINE when the destination account has
lsfGlobalFreeze, when the trust line carries the freeze bit
for the destination side, or when either deep-freeze bit is
set. checkNoRipple (:87-113) returns terNO_LINE for a missing
line and terNO_RIPPLE when both adjacent lines disallow
rippling through the middle account; canTransfer for IOU
(src/libxrpl/ledger/View.cpp:3377-3405) returns terNO_RIPPLE
when rippling is disabled on both the from and to lines,
with issuer-side transfers always allowed. [ANALISIS] Harness
ripple_freeze_and_no_ripple. These ter results surface from
the engine as tecPATH_DRY after the retry rewrite above, so
a frozen or no-ripple path is indistinguishable from a dry
path in the final result code.
[FAKTA] Clawback interaction: Payment.cpp never reads
lsfAllowTrustLineClawback. The clawback capability is
enforced in the Clawback transactor, whose preclaim helper
returns tecNO_PERMISSION when the issuer lacks
lsfAllowTrustLineClawback or has lsfNoFreeze
(Clawback.cpp:116-120). [ANALISIS] A payment into a
clawback-enabled trust line succeeds by the ordinary ripple
rules and remains clawback-able afterwards; nothing in the
payment reserves or blocks that.

## P7. MPT payments: auth, freeze, rate, partial, delivered

[FAKTA] MPT branch order (:543-569): requireAuth for the
source, requireAuth for the destination, canTransfer, then
verifyDepositPreauth unconditionally (no feature test at
this call site, so a stored lsfDepositAuth blocks an
unpreauthorized MPT payment even with featureDepositAuth
disabled, through the helper's own flag test). requireAuth
for MPT (View.cpp:3160-3253) returns tecNO_AUTH when the
issuance requires authorization and the account's MPToken is
missing or unauthorized; canTransfer for MPT
(View.cpp:3357-3375) returns tecOBJECT_NOT_FOUND for a
missing issuance and tecNO_AUTH for a holder-to-holder
transfer when lsfMPTCanTransfer is not set. [ANALISIS]
Harness mpt_auth_cantransfer_deposit_order.
[FAKTA] Freeze and rate (:571-587): only for holder-to-holder
payments (neither side is the issuer), isAnyFrozen over both
accounts returns tecLOCKED, and the issuance transfer rate
applies. isAnyFrozen (View.cpp:284-303) covers global
freeze, individual freeze, and vault pseudo-account freeze.
Issuer-to-holder and holder-to-issuer payments skip both the
freeze test and the rate, using QUALITY_ONE 1000000000
(include/xrpl/protocol/Quality.h:102). [ANALISIS] Harness
mpt_freeze_holder_vs_issuer. A frozen holder can still send
back to the issuer, and the issuer can still send to a frozen
holder, by this branch structure.
[FAKTA] Rate and partial arithmetic (:589-607): required
source is multiply(dstAmount, rate) with no rounding;
under tfPartialPayment, a required amount above the
max-source is capped to the max-source and the delivered
amount becomes divide(maxSource, rate). Without partial, or
with the delivered amount below sfDeliverMin, the result is
tecPATH_PARTIAL. [ANALISIS] Harness
mpt_transfer_rate_partial. SendMax below the Amount is
therefore a partial-delivery shape for MPT exactly as for
IOU, decided here rather than in preflight.
[FAKTA] Send and delivered amount (:609-626): accountSend
runs in a PaymentSandbox applied only on tesSUCCESS;
accountSend dispatches MPT amounts to accountSendMPT
(View.cpp:2809-2828, :2769-2792), which is a no-op success
for a zero amount or self-send. On success, ctx.deliver is
called with the actual delivered amount only under
fixMPTDeliveredAmount and only when it differs from
sfAmount; without the fix, a partial or rate-reduced MPT
payment records no delivered-amount override. tecINSUFFICIENT_FUNDS
and tecPATH_DRY from accountSend are rewritten to
tecPATH_PARTIAL; other results pass through. [ANALISIS]
Harness mpt_delivered_amount_fix_gate,
mpt_accountsend_result_mapping.

## P8. Account-delete interaction and exact result codes

[FAKTA] Account-delete interaction is destination-side and
mirrors Payment's own destination tests with one difference:
DeleteAccount::preclaim (DeleteAccount.cpp:231-270) returns
tecNO_DST for a nonexistent destination (a delete never
creates its destination, unlike Payment), tecDST_TAG_NEEDED
for lsfRequireDestTag without a tag (:241-242), and, when no
credentials are listed, tecNO_PERMISSION for a deposit-auth
destination without preauthorization under featureDepositAuth
(:251-263). [ANALISIS] Harness
delete_destination_interaction. The small-payment anti-wedge
exception of P5 has no delete counterpart in preclaim,
because a delete moves the whole remaining balance.
[FAKTA] Codes reachable from the cited branches, with values
from include/xrpl/protocol/TER.h: telBAD_PATH_COUNT -397
(:54), telNO_DST_PARTIAL -393 (:58), temMALFORMED -299
(:87), temBAD_AMOUNT -298 (:89), temBAD_CURRENCY -297 (:90),
temBAD_SEND_XRP_LIMIT -288 (:99), temBAD_SEND_XRP_MAX -287
(:100), temBAD_SEND_XRP_NO_DIRECT -286 (:101),
temBAD_SEND_XRP_PARTIAL -285 (:102), temBAD_SEND_XRP_PATHS
-284 (:103), temDST_NEEDED -278 (:109), temINVALID_FLAG -276
(:111), temREDUNDANT -275 (:112), temDISABLED -273 (:114),
tefEXCEPTION -193 (:172), tefINTERNAL -192 (:173),
terNO_LINE -94 (:219), terNO_RIPPLE -90 (:224), tesSUCCESS 0
(:244), tecPATH_PARTIAL 101 (:282), tecUNFUNDED_PAYMENT 104
(:285), tecNO_DST 124 (:290), tecNO_DST_INSUF_XRP 125
(:291), tecPATH_DRY 128 (:294), tecNO_AUTH 134 (:300),
tecNO_LINE 135 (:301), tecNO_PERMISSION 139 (:305),
tecDST_TAG_NEEDED 143 (:309), tecINTERNAL 144 (:310),
tecEXPIRED 148 (:314), tecINSUFFICIENT_FUNDS 159 (:325),
tecOBJECT_NOT_FOUND 160 (:326), tecLOCKED 192 (:358),
tecBAD_CREDENTIALS 193 (:359), tecNO_DELEGATE_PERMISSION 198
(:364). [ESTIMASI] Harness constants digest
`b7c65fb0d0bdc37f122accb22ecd3115342b6f47a3c499294d067a0f6035af20`
is the SHA-256 of the canonical JSON of the harness CONSTANTS
object; it is a model fingerprint, not a source value.
[ANALISIS] The two tel codes (path count, partial account
creation) are the only local-class rejections, both in
preclaim and both open-ledger only; every preflight rejection
is tem, and every doApply rejection is tec or tef. A tel
outcome therefore does not have the same forwarding semantics
as the tec outcomes around it, by result class.

## Negative cases summary

[FAKTA] Zero or negative Amount or SendMax, temBAD_AMOUNT;
DeliverMin without tfPartialPayment, at or below zero, in a
different asset, or above the Amount, temBAD_AMOUNT; MPT
amount without the amendment, temDISABLED; credential or
domain fields without their amendments, temDISABLED; MPT
with paths or inconsistent SendMax asset, temMALFORMED;
empty, oversized, or duplicate credential lists,
temMALFORMED; zero destination, temDST_NEEDED; bad-currency
encoding on either side, temBAD_CURRENCY; native amount above
cMaxNativeN, temBAD_AMOUNT; self-payment in the same token
without paths, temREDUNDANT; XRP-direct SendMax, paths,
partial, limit-quality, or no-ripple-direct, the five
temBAD_SEND_XRP_* codes; MPT limit-quality or no-ripple-direct
through the generic pipeline, temINVALID_FLAG from the mask;
nonexistent destination for IOU/MPT, tecNO_DST; partial
account creation on an open ledger, telNO_DST_PARTIAL;
creation below the base reserve, tecNO_DST_INSUF_XRP;
RequireDestTag without a tag, tecDST_TAG_NEEDED; more than 6
paths or a path over 8 steps on an open ledger,
telBAD_PATH_COUNT; invalid credentials, tecBAD_CREDENTIALS;
domain non-membership, tecNO_PERMISSION; delegated payment
outside mint/burn shapes, tecNO_DELEGATE_PERMISSION, and
delegated MPT without fixDelegateV1_1, tefEXCEPTION; direct
XRP below amount plus max(reserve, fee),
tecUNFUNDED_PAYMENT; pseudo-account destination,
tecNO_PERMISSION; deposit-auth destination without
preauthorization, tecNO_PERMISSION, or with expired
credentials, tecEXPIRED; ripple payment to a deposit-auth
destination without DepositPreauth, tecNO_PERMISSION; engine
shortfall without partial, tecPATH_PARTIAL; partial delivery
of zero, tecPATH_DRY; delivered below DeliverMin,
tecPATH_PARTIAL; frozen or no-ripple path, terNO_LINE or
terNO_RIPPLE rewritten to tecPATH_DRY; MPT unauthorized
holder, tecNO_AUTH; missing MPT issuance,
tecOBJECT_NOT_FOUND; frozen holder-to-holder MPT, tecLOCKED;
MPT required source above SendMax without partial, or
delivered below DeliverMin, tecPATH_PARTIAL. Each is a
harness case or a documented-only row in INDEX.md.

## What this does not prove

[ANALYSIS] This pack traces source at one pinned commit and
models branch order in Python. It does not execute postfiatd,
does not observe any ledger or live amendment activation
state, and does not prove fee, sequence, load, or consensus
behaviour beyond the cited generic order. The payment
engine's strand construction, offer/AMM crossing, quality
rounding, and trust-line balance arithmetic are cited only
where they decide a Payment-visible result; the harness
actualOut is an abstract stand-in for engine output, and its
integer rate arithmetic does not reproduce STAmount
mantissa/exponent rounding. Whether tec outcomes commit fee,
sequence, sandbox, or destination-creation effects is a
framework property this pack does not establish.
Amendment Supported/vote defaults are source defaults, not
activation claims; gated branches are reported for both
states. Credential authorization internals, permissioned
domain membership, pseudo-account detection, and delegate
entry loading are documented from their call sites, not
re-derived. Invariant checks on the AccountRoot and trust
line entries, if any, were not traced and are not claimed
either way.
