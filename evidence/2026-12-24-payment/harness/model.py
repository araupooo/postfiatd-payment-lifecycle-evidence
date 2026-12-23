#!/usr/bin/env python3
"""Offline postfiatd Payment lifecycle model.

Pinned postfiatd 0085a1ff885d6a446369cf73a4430f75af22be55.
Tx type (include/xrpl/protocol/detail/transactions.macro:46-60):
ttPAYMENT 0, Delegation::delegatable, uint256{} feature field,
createAcct; sfDestination/sfAmount required (Amount
soeMPTSupported), sfSendMax/sfDeliverMin optional
soeMPTSupported, sfPaths soeDEFAULT, sfInvoiceID,
sfDestinationTag, sfCredentialIDs, sfDomainID optional.
Entry ltACCOUNT_ROOT 0x0061
(include/xrpl/protocol/detail/ledger_entries.macro:148-173).
Flags include/xrpl/protocol/TxFlags.h:60-63 universal pair,
:107-112 tfNoRippleDirect 0x00010000, tfPartialPayment
0x00020000, tfLimitQuality 0x00040000, tfPaymentMask,
tfMPTPaymentMask (partial only). Ledger flags
include/xrpl/protocol/LedgerFormats.h:125-151
(lsfRequireDestTag :126, lsfDisallowXRP :130,
lsfGlobalFreeze :133, lsfDepositAuth :136).
Transactor src/xrpld/app/tx/detail/Payment.cpp (722 lines;
makeTxConsequences :35-48, getMaxSourceAmount :50-66,
checkExtraFeatures :68-79, getFlagsMask :81-90, preflight
:92-251, checkPermission :253-309, preclaim :311-409,
doApply :411-720) and Payment.h:27-62 (MaxPathSize 6 :30,
MaxPathLength 8 :33, ConsequencesFactory Custom :36).
Fields (include/xrpl/protocol/detail/sfields.macro):
sfDestinationTag UINT32 :80, sfInvoiceID UINT256 :203,
sfDomainID UINT256 :220, sfAmount AMOUNT :252, sfSendMax
AMOUNT :260, sfDeliverMin AMOUNT :261, sfDestination
ACCOUNT :326, sfDelegate ACCOUNT :335, sfCredentialIDs
VECTOR256 :356, sfPaths PATHSET :359.
Features (include/xrpl/protocol/detail/features.macro):
fixDelegateV1_1 :41 Supported::no DefaultNo,
fixMPTDeliveredAmount :43 Supported::yes DefaultNo,
PermissionedDEX :50 DefaultNo, Credentials :61 DefaultYes,
MPTokensV1 :64 DefaultNo, DeletableAccounts :110
DefaultYes, DepositPreauth :119 DefaultYes, DepositAuth
:124 DefaultYes (all Supported::yes except fixDelegateV1_1).
Generic order Transactor.h:410-435 invokePreflight
(tx-type feature, checkExtraFeatures, preflight1 with
getFlagsMask, specific preflight, preflight2,
preflightSigValidated); flag-mask temINVALID_FLAG
Transactor.cpp:87-93; applySteps.cpp:171-234
invoke_preclaim (checkSeqProxy, checkPriorTxAndLastLedger,
checkSign, checkFee, checkPermission, specific preclaim).
Helpers: isLegalNet include/xrpl/protocol/STAmount.h:633-636
(native mantissa <= cMaxNativeN 100000000000000000 :76);
equalTokens include/xrpl/protocol/Asset.h:221-236;
badCurrency src/libxrpl/protocol/UintTypes.cpp:133-137
(0x5852500000000000); accountReserve
include/xrpl/protocol/Fees.h:49-53 (reserve +
ownerCount*increment); verifyDepositPreauth
src/libxrpl/ledger/CredentialHelpers.cpp:360-394;
credentials checkFields :125-149 (maxCredentialsArraySize
8, include/xrpl/protocol/Protocol.h:247), valid :155-193;
RippleCalc src/xrpld/app/paths/RippleCalc.cpp:31-136;
flow src/xrpld/app/paths/Flow.cpp:54-210; partial outcome
src/xrpld/app/paths/detail/StrandFlow.h:871-905;
checkFreeze/checkNoRipple
src/xrpld/app/paths/detail/StepChecks.h:32-113;
MPT requireAuth src/libxrpl/ledger/View.cpp:3161-3253,
canTransfer MPT :3358-3375, IOU :3377-3405, isAnyFrozen
:284-303, accountSendMPT :2769-2792, accountSend
:2809-2828; Clawback preclaim helper
src/xrpld/app/tx/detail/Clawback.cpp:105-135;
DeleteAccount preclaim
src/xrpld/app/tx/detail/DeleteAccount.cpp:231-270;
deliver() src/xrpld/app/tx/detail/ApplyContext.h:102-107.
Amounts here are abstract integer units per asset; transfer
rates are QUALITY_ONE-scaled integers. This model is
synthetic: it does not execute postfiatd code.
"""
import hashlib
import json
import sys

PIN = "0085a1ff885d6a446369cf73a4430f75af22be55"

TF = {"fully_canonical": 0x80000000, "inner_batch": 0x40000000,
      "no_ripple_direct": 0x00010000, "partial": 0x00020000,
      "limit_quality": 0x00040000}
TF_UNIVERSAL = TF["fully_canonical"] | TF["inner_batch"]
TF_PAYMENT_MASK = ~(TF_UNIVERSAL | TF["no_ripple_direct"] |
                    TF["partial"] | TF["limit_quality"]) & 0xFFFFFFFF
TF_MPT_MASK = ~(TF_UNIVERSAL | TF["partial"]) & 0xFFFFFFFF
LSF = {"require_dest_tag": 0x00020000, "disallow_xrp": 0x00080000,
       "global_freeze": 0x00400000, "deposit_auth": 0x01000000,
       "password_spent": 0x00010000}
CODES = {"telBAD_PATH_COUNT": -397, "telNO_DST_PARTIAL": -393,
         "temMALFORMED": -299, "temBAD_AMOUNT": -298,
         "temBAD_CURRENCY": -297, "temBAD_SEND_XRP_LIMIT": -288,
         "temBAD_SEND_XRP_MAX": -287,
         "temBAD_SEND_XRP_NO_DIRECT": -286,
         "temBAD_SEND_XRP_PARTIAL": -285,
         "temBAD_SEND_XRP_PATHS": -284, "temDST_NEEDED": -278,
         "temINVALID_FLAG": -276, "temREDUNDANT": -275,
         "temDISABLED": -273, "tefEXCEPTION": -193,
         "tefINTERNAL": -192, "terNO_LINE": -94,
         "terNO_RIPPLE": -90, "tesSUCCESS": 0,
         "tecPATH_PARTIAL": 101, "tecUNFUNDED_PAYMENT": 104,
         "tecNO_DST": 124, "tecNO_DST_INSUF_XRP": 125,
         "tecPATH_DRY": 128, "tecNO_AUTH": 134,
         "tecNO_LINE": 135, "tecNO_PERMISSION": 139,
         "tecDST_TAG_NEEDED": 143, "tecINTERNAL": 144,
         "tecEXPIRED": 148, "tecINSUFFICIENT_FUNDS": 159,
         "tecOBJECT_NOT_FOUND": 160, "tecLOCKED": 192,
         "tecBAD_CREDENTIALS": 193,
         "tecNO_DELEGATE_PERMISSION": 198}
CONSTANTS = {"pin": PIN, "tx_type": 0, "entry_type": 0x0061,
             "tf": TF, "tf_payment_mask": TF_PAYMENT_MASK,
             "tf_mpt_mask": TF_MPT_MASK, "lsf": LSF,
             "codes": CODES, "max_path_size": 6,
             "max_path_length": 8, "quality_one": 1000000000,
             "max_native": 100000000000000000,
             "max_credentials": 8,
             "bad_currency": 0x5852500000000000}
EXPECTED_CONSTANTS_SHA256 = "b7c65fb0d0bdc37f122accb22ecd3115342b6f47a3c499294d067a0f6035af20"

ALL_RULES = {"mpt": True, "credentials": True,
             "permissioned_dex": True, "deposit_auth": True,
             "deposit_preauth": True, "deletable": True,
             "fix_delegate": True, "fix_mpt_delivered": True}
NO_RULES = {k: False for k in ALL_RULES}


def amt(kind, value, currency=None, issuer=None, mpt_id=None):
    return {"kind": kind, "value": value, "currency": currency,
            "issuer": issuer, "mpt_id": mpt_id}


def xrp(v):
    return amt("XRP", v)


def iou(v, currency="USD", issuer="ISS"):
    return amt("IOU", v, currency, issuer)


def mpt(v, mpt_id="M1", issuer="ISS"):
    return amt("MPT", v, None, issuer, mpt_id)


def asset(a):
    return (a["kind"], a["currency"], a["issuer"], a["mpt_id"])


def equal_tokens(a, b):
    # Asset.h:221-236: currency only for IOU, mptID for MPT
    if a["kind"] == "IOU" and b["kind"] == "IOU":
        return a["currency"] == b["currency"]
    if a["kind"] == "MPT" and b["kind"] == "MPT":
        return a["mpt_id"] == b["mpt_id"]
    if a["kind"] == "XRP" and b["kind"] == "XRP":
        return True
    return False


def tx(**kw):
    base = {"flags": 0, "account": "SRC", "destination": "DST",
            "amount": xrp(100), "send_max": None,
            "deliver_min": None, "has_paths": False,
            "credential_ids": None, "domain_id": None,
            "destination_tag": None}
    base.update(kw)
    return base


def max_xrp_spend(t):
    # Payment.cpp:38-45
    m = t["send_max"] if t["send_max"] is not None else t["amount"]
    return m["value"] if m["kind"] == "XRP" else 0


def get_max_source(t):
    # Payment.cpp:50-66
    if t["send_max"] is not None:
        return t["send_max"]
    d = t["amount"]
    if d["kind"] in ("XRP", "MPT"):
        return d
    return amt("IOU", d["value"], d["currency"], t["account"])


def check_extra_features(t, rules):
    # Payment.cpp:68-79
    if t["credential_ids"] is not None and not rules["credentials"]:
        return False
    if t["domain_id"] is not None and not rules["permissioned_dex"]:
        return False
    return True


def flags_mask(t):
    # Payment.cpp:81-90
    return TF_MPT_MASK if t["amount"]["kind"] == "MPT" \
        else TF_PAYMENT_MASK


def is_legal_net(a):
    # STAmount.h:633-636
    return a["kind"] != "XRP" or \
        a["value"] <= CONSTANTS["max_native"]


def check_credential_fields(ids):
    # CredentialHelpers.cpp:125-149
    if ids is None:
        return "tesSUCCESS"
    if len(ids) == 0 or len(ids) > 8:
        return "temMALFORMED"
    if len(set(ids)) != len(ids):
        return "temMALFORMED"
    return "tesSUCCESS"


def preflight(t, rules=ALL_RULES):
    # Payment.cpp:92-251, branch order preserved
    dst = t["amount"]
    mpt_direct = dst["kind"] == "MPT"
    if mpt_direct and not rules["mpt"]:
        return "temDISABLED"
    flags = t["flags"]
    if mpt_direct and t["has_paths"]:
        return "temMALFORMED"
    partial = bool(flags & TF["partial"])
    limit_q = bool(flags & TF["limit_quality"])
    default_paths = not (flags & TF["no_ripple_direct"])
    has_max = t["send_max"] is not None
    deliver_min = t["deliver_min"]
    max_src = get_max_source(t)
    if (mpt_direct and asset(dst) != asset(max_src)) or \
            (not mpt_direct and max_src["kind"] == "MPT"):
        return "temMALFORMED"
    xrp_direct = max_src["kind"] == "XRP" and dst["kind"] == "XRP"
    if not is_legal_net(dst) or not is_legal_net(max_src):
        return "temBAD_AMOUNT"
    if not t["destination"]:
        return "temDST_NEEDED"
    if has_max and max_src["value"] <= 0:
        return "temBAD_AMOUNT"
    if dst["value"] <= 0:
        return "temBAD_AMOUNT"
    if dst["currency"] == "BAD" or max_src["currency"] == "BAD":
        return "temBAD_CURRENCY"
    if t["account"] == t["destination"] and \
            equal_tokens(max_src, dst) and not t["has_paths"]:
        return "temREDUNDANT"
    if xrp_direct and has_max:
        return "temBAD_SEND_XRP_MAX"
    if (xrp_direct or mpt_direct) and t["has_paths"]:
        return "temBAD_SEND_XRP_PATHS"
    if xrp_direct and partial:
        return "temBAD_SEND_XRP_PARTIAL"
    if (xrp_direct or mpt_direct) and limit_q:
        return "temBAD_SEND_XRP_LIMIT"
    if (xrp_direct or mpt_direct) and not default_paths:
        return "temBAD_SEND_XRP_NO_DIRECT"
    if deliver_min is not None:
        if not partial:
            return "temBAD_AMOUNT"
        if not is_legal_net(deliver_min) or \
                deliver_min["value"] <= 0:
            return "temBAD_AMOUNT"
        if asset(deliver_min) != asset(dst):
            return "temBAD_AMOUNT"
        if deliver_min["value"] > dst["value"]:
            return "temBAD_AMOUNT"
    err = check_credential_fields(t["credential_ids"])
    if err != "tesSUCCESS":
        return err
    return "tesSUCCESS"


def generic_preflight(t, rules=ALL_RULES):
    # Transactor.h:410-435 + Transactor.cpp:87-93
    if not check_extra_features(t, rules):
        return "temDISABLED"
    if t["flags"] & flags_mask(t):
        return "temINVALID_FLAG"
    return preflight(t, rules)


def check_permission(t, delegate=None, granular=(), tx_perm=False,
                     rules=ALL_RULES):
    # Payment.cpp:253-309; delegate None/False/True as in pack4
    if delegate is None:
        return "tesSUCCESS"
    if delegate is False:
        return "tecNO_DELEGATE_PERMISSION"
    if tx_perm:
        return "tesSUCCESS"
    dst = t["amount"]
    if rules["fix_delegate"]:
        if t["send_max"] is not None and \
                asset(t["send_max"]) != asset(dst):
            return "tecNO_DELEGATE_PERMISSION"
        if "PaymentMint" in granular and dst["kind"] != "XRP" and \
                dst["issuer"] == t["account"]:
            return "tesSUCCESS"
        if "PaymentBurn" in granular and dst["kind"] != "XRP" and \
                dst["issuer"] == t["destination"]:
            return "tesSUCCESS"
        return "tecNO_DELEGATE_PERMISSION"
    if dst["kind"] == "MPT":
        return "tefEXCEPTION"
    if "PaymentMint" in granular and dst["kind"] != "XRP" and \
            dst["issuer"] == t["account"]:
        return "tesSUCCESS"
    if "PaymentBurn" in granular and dst["kind"] != "XRP" and \
            dst["issuer"] == t["destination"]:
        return "tesSUCCESS"
    return "tecNO_DELEGATE_PERMISSION"


def preclaim(t, dst_exists=True, dst_flags=0, open_ledger=True,
             reserve0=10, paths=(), credential_err="tesSUCCESS",
             src_in_domain=True, dst_in_domain=True):
    # Payment.cpp:311-409
    partial = bool(t["flags"] & TF["partial"])
    dst = t["amount"]
    if not dst_exists:
        if dst["kind"] != "XRP":
            return "tecNO_DST"
        if open_ledger and partial:
            return "telNO_DST_PARTIAL"
        if dst["value"] < reserve0:
            return "tecNO_DST_INSUF_XRP"
    elif (dst_flags & LSF["require_dest_tag"]) and \
            t["destination_tag"] is None:
        return "tecDST_TAG_NEEDED"
    if (t["has_paths"] or t["send_max"] is not None or
            dst["kind"] != "XRP") and open_ledger:
        if len(paths) > 6 or any(len(p) > 8 for p in paths):
            return "telBAD_PATH_COUNT"
    if credential_err != "tesSUCCESS":
        return credential_err
    if t["domain_id"] is not None:
        if not src_in_domain:
            return "tecNO_PERMISSION"
        if not dst_in_domain:
            return "tecNO_PERMISSION"
    return "tesSUCCESS"


def verify_deposit_preauth(src, dst, dst_flags, preauthed=False,
                           credential_ids=None,
                           credential_ok=False, expired=False):
    # CredentialHelpers.cpp:360-394; no feature check inside
    if credential_ids is not None and expired:
        return "tecEXPIRED"
    if dst_flags & LSF["deposit_auth"]:
        if src != dst and not preauthed:
            if credential_ids is None:
                return "tecNO_PERMISSION"
            return "tesSUCCESS" if credential_ok \
                else "tecNO_PERMISSION"
    return "tesSUCCESS"


def dst_creation_seqno(rules, ledger_seq):
    # Payment.cpp:439-448
    return ledger_seq if rules["deletable"] else 1


def direct_xrp(t, prior_balance, fee=1, reserve=10,
               dst_balance=0, dst_flags=0, pseudo=False,
               rules=ALL_RULES, preauthed=False,
               credential_ids=None, credential_ok=False,
               expired=False, base_reserve=10):
    # Payment.cpp:629-720; returns (code, src_bal, dst_bal, flags)
    dst = t["amount"]["value"]
    mmm = max(reserve, fee)
    if prior_balance < dst + mmm:
        return ("tecUNFUNDED_PAYMENT", prior_balance,
                dst_balance, dst_flags)
    if pseudo:
        return ("tecNO_PERMISSION", prior_balance,
                dst_balance, dst_flags)
    if rules["deposit_auth"]:
        if dst > base_reserve or dst_balance > base_reserve:
            err = verify_deposit_preauth(
                t["account"], t["destination"], dst_flags,
                preauthed, credential_ids, credential_ok, expired)
            if err != "tesSUCCESS":
                return (err, prior_balance, dst_balance, dst_flags)
    src_bal = prior_balance - fee - dst
    new_flags = dst_flags & ~LSF["password_spent"]
    return ("tesSUCCESS", src_bal, dst_balance + dst, new_flags)


def ripple_gate(t, dst_flags, rules=ALL_RULES, preauthed=False,
                credential_ids=None, credential_ok=False,
                expired=False):
    # Payment.cpp:458-494 (ripple branch entry)
    ripple = (t["has_paths"] or t["send_max"] is not None or
              t["amount"]["kind"] != "XRP") and \
        t["amount"]["kind"] != "MPT"
    req = bool(dst_flags & LSF["deposit_auth"]) and \
        rules["deposit_auth"]
    if not rules["deposit_preauth"] and ripple and req:
        return "tecNO_PERMISSION"
    if ripple and rules["deposit_preauth"] and \
            rules["deposit_auth"]:
        return verify_deposit_preauth(
            t["account"], t["destination"], dst_flags,
            preauthed, credential_ids, credential_ok, expired)
    return "tesSUCCESS"


def ripple_inputs(t):
    # Payment.cpp:496-500 + RippleCalc.cpp:74-96
    max_src = get_max_source(t)
    limit_q = None
    if (t["flags"] & TF["limit_quality"]) and \
            max_src["value"] > 0:
        limit_q = (max_src["value"], t["amount"]["value"])
    return {"partial": bool(t["flags"] & TF["partial"]),
            "default_paths": not (t["flags"] &
                                  TF["no_ripple_direct"]),
            "limit_quality": limit_q}


def flow_outcome(requested, actual_out, partial):
    # StrandFlow.h:871-905 (non-crossing payment)
    if actual_out != requested:
        if actual_out > requested:
            return "tefEXCEPTION"
        if not partial:
            return "tecPATH_PARTIAL"
        if actual_out == 0:
            return "tecPATH_DRY"
    return "tesSUCCESS"


def ripple_result(t, flow_code, actual_out):
    # Payment.cpp:523-541; returns (code, delivered_or_None)
    if flow_code == "tesSUCCESS" and \
            actual_out != t["amount"]["value"]:
        dm = t["deliver_min"]
        if dm is not None and actual_out < dm["value"]:
            return ("tecPATH_PARTIAL", None)
        return ("tesSUCCESS", actual_out)
    if flow_code.startswith("ter"):
        return ("tecPATH_DRY", None)
    return (flow_code, None)


def check_freeze(dst_global=False, line_freeze=False,
                 deep_freeze=False):
    # StepChecks.h:32-85
    if dst_global or line_freeze or deep_freeze:
        return "terNO_LINE"
    return "tesSUCCESS"


def check_no_ripple(in_no_ripple, out_no_ripple,
                    lines_exist=True):
    # StepChecks.h:87-113
    if not lines_exist:
        return "terNO_LINE"
    if in_no_ripple and out_no_ripple:
        return "terNO_RIPPLE"
    return "tesSUCCESS"


def can_transfer_iou(issuer, frm, to, from_disabled, to_disabled):
    # View.cpp:3377-3405
    if issuer in (frm, to):
        return "tesSUCCESS"
    if from_disabled and to_disabled:
        return "terNO_RIPPLE"
    return "tesSUCCESS"


def mpt_payment(t, src_auth="tesSUCCESS", dst_auth="tesSUCCESS",
                can_transfer="tesSUCCESS", dst_flags=0,
                preauthed=False, credential_ids=None,
                credential_ok=False, expired=False,
                frozen=False, rate=1000000000,
                send_result="tesSUCCESS", rules=ALL_RULES):
    # Payment.cpp:543-627; returns (code, delivered_or_None,
    # amount_deliver_or_None)
    if src_auth != "tesSUCCESS":
        return (src_auth, None, None)
    if dst_auth != "tesSUCCESS":
        return (dst_auth, None, None)
    if can_transfer != "tesSUCCESS":
        return (can_transfer, None, None)
    err = verify_deposit_preauth(
        t["account"], t["destination"], dst_flags, preauthed,
        credential_ids, credential_ok, expired)
    if err != "tesSUCCESS":
        return (err, None, None)
    issuer = t["amount"]["issuer"]
    eff_rate = 1000000000
    if t["account"] != issuer and t["destination"] != issuer:
        if frozen:
            return ("tecLOCKED", None, None)
        eff_rate = rate
    dst = t["amount"]["value"]
    max_src = get_max_source(t)["value"]
    deliver = dst
    required = dst * eff_rate // 1000000000
    partial = bool(t["flags"] & TF["partial"])
    if partial and required > max_src:
        required = max_src
        deliver = max_src * 1000000000 // eff_rate
    dm = t["deliver_min"]
    if required > max_src or \
            (dm is not None and deliver < dm["value"]):
        return ("tecPATH_PARTIAL", None, None)
    if send_result == "tesSUCCESS":
        delivered = deliver if (rules["fix_mpt_delivered"] and
                                deliver != dst) else None
        return ("tesSUCCESS", delivered, deliver)
    if send_result in ("tecINSUFFICIENT_FUNDS", "tecPATH_DRY"):
        return ("tecPATH_PARTIAL", None, None)
    return (send_result, None, None)


def delete_destination(dst_exists=True, dst_flags=0, has_tag=False,
                       rules=ALL_RULES, preauthed=False,
                       credential_ids=None):
    # DeleteAccount.cpp:237-263 (destination side only)
    if not dst_exists:
        return "tecNO_DST"
    if (dst_flags & LSF["require_dest_tag"]) and not has_tag:
        return "tecDST_TAG_NEEDED"
    if credential_ids is None and rules["deposit_auth"] and \
            (dst_flags & LSF["deposit_auth"]) and not preauthed:
        return "tecNO_PERMISSION"
    return "tesSUCCESS"


CASES = []


def case(name, expected, actual):
    CASES.append({"case": name, "expected": expected,
                  "actual": actual, "pass": expected == actual})


def main():
    case("constants_and_types",
         [0, 0x0061, 6, 8, 0x00020000, 1000000000],
         [CONSTANTS["tx_type"], CONSTANTS["entry_type"],
          CONSTANTS["max_path_size"],
          CONSTANTS["max_path_length"], TF["partial"],
          CONSTANTS["quality_one"]])
    case("flags_mask_payment_vs_mpt",
         [0, 0, TF["limit_quality"], TF["no_ripple_direct"], 0],
         [TF["partial"] & TF_PAYMENT_MASK,
          TF_UNIVERSAL & TF_PAYMENT_MASK,
          TF["limit_quality"] & TF_MPT_MASK,
          TF["no_ripple_direct"] & TF_MPT_MASK,
          TF["partial"] & TF_MPT_MASK])
    case("consequences_max_xrp_spend",
         [100, 0, 50, 0],
         [max_xrp_spend(tx()),
          max_xrp_spend(tx(amount=iou(100))),
          max_xrp_spend(tx(amount=iou(100), send_max=xrp(50))),
          max_xrp_spend(tx(amount=xrp(100),
                           send_max=iou(50)))])
    case("check_extra_features_gates",
         ["temDISABLED", "temDISABLED", "tesSUCCESS"],
         [generic_preflight(tx(credential_ids=["a"]),
                            dict(ALL_RULES, credentials=False)),
          generic_preflight(tx(domain_id="D"),
                            dict(ALL_RULES,
                                 permissioned_dex=False)),
          generic_preflight(tx(credential_ids=["a"],
                               domain_id="D"))])
    case("get_max_source_amount",
         [("IOU", "SRC", 100), ("XRP", None, 100),
          ("MPT", "ISS", 100), ("IOU", "OTHER", 40)],
         [(lambda a: (a["kind"], a["issuer"], a["value"]))(
             get_max_source(tx(amount=iou(100)))),
          (lambda a: (a["kind"], a["issuer"], a["value"]))(
             get_max_source(tx())),
          (lambda a: (a["kind"], a["issuer"], a["value"]))(
             get_max_source(tx(amount=mpt(100)))),
          (lambda a: (a["kind"], a["issuer"], a["value"]))(
             get_max_source(tx(amount=iou(100),
                               send_max=iou(40, issuer="OTHER"))))])
    case("preflight_mpt_disabled_and_paths",
         ["temDISABLED", "temMALFORMED", "tesSUCCESS"],
         [preflight(tx(amount=mpt(100)), NO_RULES),
          preflight(tx(amount=mpt(100), has_paths=True)),
          preflight(tx(amount=mpt(100)))])
    case("preflight_inconsistent_issues",
         ["temMALFORMED", "temMALFORMED", "tesSUCCESS"],
         [preflight(tx(amount=mpt(100), send_max=iou(100))),
          preflight(tx(amount=iou(100), send_max=mpt(100))),
          preflight(tx(amount=mpt(100), send_max=mpt(90)))])
    case("preflight_legal_net_bounds",
         ["tesSUCCESS", "temBAD_AMOUNT", "tesSUCCESS"],
         [preflight(tx(amount=xrp(CONSTANTS["max_native"]))),
          preflight(tx(amount=xrp(CONSTANTS["max_native"] + 1))),
          preflight(tx(amount=iou(10**30)))])
    case("preflight_dst_and_amount_order",
         ["temDST_NEEDED", "temBAD_AMOUNT", "temBAD_AMOUNT"],
         [preflight(tx(destination=None, amount=xrp(0))),
          preflight(tx(amount=iou(100), send_max=iou(0))),
          preflight(tx(amount=xrp(0), send_max=iou(0)))])
    case("preflight_zero_negative_amounts",
         ["temBAD_AMOUNT", "temBAD_AMOUNT", "temBAD_AMOUNT"],
         [preflight(tx(amount=xrp(0))),
          preflight(tx(amount=iou(-5))),
          preflight(tx(amount=iou(100), send_max=iou(-1)))])
    case("preflight_bad_currency",
         ["temBAD_CURRENCY", "temBAD_CURRENCY", "tesSUCCESS"],
         [preflight(tx(amount=iou(100, currency="BAD"))),
          preflight(tx(amount=iou(100),
                       send_max=iou(100, currency="BAD"))),
          preflight(tx(amount=iou(100)))])
    case("preflight_self_payment_redundant",
         ["temREDUNDANT", "tesSUCCESS", "temREDUNDANT",
          "tesSUCCESS"],
         [preflight(tx(destination="SRC")),
          preflight(tx(destination="SRC", amount=iou(100),
                       has_paths=True)),
          preflight(tx(destination="SRC", amount=iou(100),
                       send_max=iou(100, issuer="OTHER"))),
          preflight(tx(destination="SRC", amount=iou(100),
                       send_max=iou(100, currency="EUR")))])
    case("preflight_xrp_direct_redundancies",
         ["temBAD_SEND_XRP_MAX", "temBAD_SEND_XRP_PATHS",
          "temBAD_SEND_XRP_PARTIAL", "temBAD_SEND_XRP_LIMIT",
          "temBAD_SEND_XRP_NO_DIRECT"],
         [preflight(tx(send_max=xrp(100))),
          preflight(tx(has_paths=True)),
          preflight(tx(flags=TF["partial"])),
          preflight(tx(flags=TF["limit_quality"])),
          preflight(tx(flags=TF["no_ripple_direct"]))])
    case("preflight_mpt_flag_layers",
         ["temBAD_SEND_XRP_LIMIT", "temINVALID_FLAG",
          "temBAD_SEND_XRP_NO_DIRECT", "temINVALID_FLAG",
          "tesSUCCESS"],
         [preflight(tx(amount=mpt(100),
                       flags=TF["limit_quality"])),
          generic_preflight(tx(amount=mpt(100),
                               flags=TF["limit_quality"])),
          preflight(tx(amount=mpt(100),
                       flags=TF["no_ripple_direct"])),
          generic_preflight(tx(amount=mpt(100),
                               flags=TF["no_ripple_direct"])),
          generic_preflight(tx(amount=mpt(100),
                               flags=TF["partial"]))])
    case("preflight_delivermin_without_partial",
         ["temBAD_AMOUNT", "tesSUCCESS"],
         [preflight(tx(amount=iou(100), deliver_min=iou(50))),
          preflight(tx(amount=iou(100), flags=TF["partial"],
                       deliver_min=iou(50)))])
    case("preflight_delivermin_bounds",
         ["temBAD_AMOUNT", "temBAD_AMOUNT", "temBAD_AMOUNT",
          "tesSUCCESS"],
         [preflight(tx(amount=iou(100), flags=TF["partial"],
                       deliver_min=iou(0))),
          preflight(tx(amount=iou(100), flags=TF["partial"],
                       deliver_min=iou(101))),
          preflight(tx(amount=iou(100), flags=TF["partial"],
                       deliver_min=iou(50, currency="EUR"))),
          preflight(tx(amount=iou(100), flags=TF["partial"],
                       deliver_min=iou(100)))])
    case("preflight_branch_order",
         ["temDISABLED", "temREDUNDANT", "temBAD_SEND_XRP_MAX",
          "temBAD_AMOUNT"],
         [preflight(tx(amount=mpt(100), has_paths=True),
                    NO_RULES),
          preflight(tx(destination="SRC", send_max=xrp(100))),
          preflight(tx(send_max=xrp(100), flags=TF["partial"],
                       deliver_min=xrp(50))),
          preflight(tx(amount=iou(100), deliver_min=iou(50),
                       credential_ids=[]))])
    case("preflight_credentials_fields",
         ["temMALFORMED", "temMALFORMED", "temMALFORMED",
          "tesSUCCESS"],
         [preflight(tx(credential_ids=[])),
          preflight(tx(credential_ids=[str(i)
                                       for i in range(9)])),
          preflight(tx(credential_ids=["a", "a"])),
          preflight(tx(credential_ids=["a", "b"]))])
    case("check_permission_delegate_basic",
         ["tesSUCCESS", "tecNO_DELEGATE_PERMISSION",
          "tesSUCCESS"],
         [check_permission(tx(amount=iou(100))),
          check_permission(tx(amount=iou(100)), delegate=False),
          check_permission(tx(amount=iou(100)), delegate=True,
                           tx_perm=True)])
    case("check_permission_granular_mint_burn",
         ["tesSUCCESS", "tesSUCCESS",
          "tecNO_DELEGATE_PERMISSION"],
         [check_permission(tx(amount=iou(100, issuer="SRC")),
                           delegate=True,
                           granular=("PaymentMint",),
                           rules=dict(ALL_RULES,
                                      fix_delegate=False)),
          check_permission(tx(amount=iou(100, issuer="DST")),
                           delegate=True,
                           granular=("PaymentBurn",),
                           rules=dict(ALL_RULES,
                                      fix_delegate=False)),
          check_permission(tx(amount=iou(100, issuer="ISS")),
                           delegate=True,
                           granular=("PaymentMint", "PaymentBurn"),
                           rules=dict(ALL_RULES,
                                      fix_delegate=False))])
    case("check_permission_fix_delegate",
         ["tecNO_DELEGATE_PERMISSION", "tesSUCCESS",
          "tecNO_DELEGATE_PERMISSION"],
         [check_permission(tx(amount=iou(100, issuer="SRC"),
                              send_max=xrp(50)),
                           delegate=True,
                           granular=("PaymentMint",)),
          check_permission(tx(amount=mpt(100, issuer="SRC")),
                           delegate=True,
                           granular=("PaymentMint",)),
          check_permission(tx(amount=xrp(100)),
                           delegate=True,
                           granular=("PaymentMint",))])
    case("check_permission_mpt_tef_exception",
         ["tefEXCEPTION", "tesSUCCESS"],
         [check_permission(tx(amount=mpt(100)), delegate=True,
                           granular=("PaymentMint",),
                           rules=dict(ALL_RULES,
                                      fix_delegate=False)),
          check_permission(tx(amount=mpt(100, issuer="SRC")),
                           delegate=True,
                           granular=("PaymentMint",))])
    case("preclaim_nonexistent_dst",
         ["tecNO_DST", "tecNO_DST", "tecNO_DST_INSUF_XRP",
          "tesSUCCESS"],
         [preclaim(tx(amount=iou(100)), dst_exists=False),
          preclaim(tx(amount=mpt(100)), dst_exists=False),
          preclaim(tx(amount=xrp(9)), dst_exists=False),
          preclaim(tx(amount=xrp(10)), dst_exists=False)])
    case("preclaim_partial_create_account",
         ["telNO_DST_PARTIAL", "tesSUCCESS", "tecNO_DST"],
         [preclaim(tx(amount=xrp(100), send_max=iou(100),
                      flags=TF["partial"]), dst_exists=False),
          preclaim(tx(amount=xrp(100), send_max=iou(100),
                      flags=TF["partial"]), dst_exists=False,
                   open_ledger=False),
          preclaim(tx(amount=iou(100), flags=TF["partial"]),
                   dst_exists=False)])
    case("preclaim_require_dest_tag",
         ["tecDST_TAG_NEEDED", "tesSUCCESS", "tesSUCCESS"],
         [preclaim(tx(), dst_flags=LSF["require_dest_tag"]),
          preclaim(tx(destination_tag=7),
                   dst_flags=LSF["require_dest_tag"]),
          preclaim(tx(amount=xrp(10)), dst_exists=False)])
    case("preclaim_path_count_bounds",
         ["tesSUCCESS", "telBAD_PATH_COUNT", "telBAD_PATH_COUNT",
          "tesSUCCESS"],
         [preclaim(tx(amount=iou(100), has_paths=True),
                   paths=[list(range(8))] * 6),
          preclaim(tx(amount=iou(100), has_paths=True),
                   paths=[[]] * 7),
          preclaim(tx(amount=iou(100), has_paths=True),
                   paths=[list(range(9))]),
          preclaim(tx(amount=iou(100), has_paths=True),
                   paths=[[]] * 7, open_ledger=False)])
    case("preclaim_credentials_and_domain",
         ["tecBAD_CREDENTIALS", "tecNO_PERMISSION",
          "tecNO_PERMISSION", "tesSUCCESS"],
         [preclaim(tx(domain_id="D"),
                   credential_err="tecBAD_CREDENTIALS",
                   src_in_domain=False),
          preclaim(tx(domain_id="D"), src_in_domain=False),
          preclaim(tx(domain_id="D"), dst_in_domain=False),
          preclaim(tx(domain_id="D"))])
    case("direct_xrp_reserve_unfunded",
         ["tecUNFUNDED_PAYMENT", "tesSUCCESS",
          "tecUNFUNDED_PAYMENT", "tesSUCCESS"],
         [direct_xrp(tx(amount=xrp(100)), 109)[0],
          direct_xrp(tx(amount=xrp(100)), 110)[0],
          direct_xrp(tx(amount=xrp(100)), 115, fee=20)[0],
          direct_xrp(tx(amount=xrp(100)), 120, fee=20)[0]])
    case("direct_xrp_pseudo_and_deposit_order",
         ["tecUNFUNDED_PAYMENT", "tecNO_PERMISSION",
          "tecNO_PERMISSION"],
         [direct_xrp(tx(amount=xrp(100)), 50, pseudo=True)[0],
          direct_xrp(tx(amount=xrp(100)), 500, pseudo=True)[0],
          direct_xrp(tx(amount=xrp(100)), 500,
                     dst_flags=LSF["deposit_auth"])[0]])
    case("direct_xrp_deposit_auth_small_exception",
         ["tesSUCCESS", "tecNO_PERMISSION", "tesSUCCESS",
          "tesSUCCESS", "tecEXPIRED"],
         [direct_xrp(tx(amount=xrp(10)), 500, dst_balance=10,
                     dst_flags=LSF["deposit_auth"])[0],
          direct_xrp(tx(amount=xrp(10)), 500, dst_balance=11,
                     dst_flags=LSF["deposit_auth"])[0],
          direct_xrp(tx(amount=xrp(100)), 500,
                     dst_flags=LSF["deposit_auth"],
                     preauthed=True)[0],
          direct_xrp(tx(amount=xrp(100)), 500,
                     dst_flags=LSF["deposit_auth"],
                     rules=NO_RULES)[0],
          direct_xrp(tx(amount=xrp(100)), 500,
                     dst_flags=LSF["deposit_auth"],
                     credential_ids=["a"], expired=True)[0]])
    case("direct_xrp_success_balance_password",
         ["tesSUCCESS", 399, 150, 0, 4242, 1],
         list(direct_xrp(tx(amount=xrp(100)), 500,
                         dst_balance=50,
                         dst_flags=LSF["password_spent"])) +
         [dst_creation_seqno(ALL_RULES, 4242),
          dst_creation_seqno(NO_RULES, 4242)])
    case("ripple_deposit_auth_gate",
         ["tecNO_PERMISSION", "tesSUCCESS", "tecNO_PERMISSION",
          "tesSUCCESS"],
         [ripple_gate(tx(amount=iou(100)),
                      LSF["deposit_auth"],
                      dict(ALL_RULES, deposit_preauth=False)),
          ripple_gate(tx(amount=xrp(100)),
                      LSF["deposit_auth"],
                      dict(ALL_RULES, deposit_preauth=False)),
          ripple_gate(tx(amount=iou(100)),
                      LSF["deposit_auth"]),
          ripple_gate(tx(amount=iou(100)),
                      LSF["deposit_auth"], preauthed=True)])
    case("ripple_inputs_limit_quality",
         [True, False, (80, 100), None],
         [ripple_inputs(tx(amount=iou(100), send_max=iou(80),
                           flags=TF["partial"] |
                           TF["limit_quality"] |
                           TF["no_ripple_direct"]))["partial"],
          ripple_inputs(tx(amount=iou(100), send_max=iou(80),
                           flags=TF["no_ripple_direct"]))
          ["default_paths"],
          ripple_inputs(tx(amount=iou(100), send_max=iou(80),
                           flags=TF["limit_quality"]))
          ["limit_quality"],
          ripple_inputs(tx(amount=iou(100), send_max=iou(80)))
          ["limit_quality"]])
    case("ripple_partial_delivered",
         ["tesSUCCESS", "tecPATH_PARTIAL", "tecPATH_DRY",
          "tefEXCEPTION", 60, "tesSUCCESS", "tesSUCCESS"],
         [flow_outcome(100, 100, False),
          flow_outcome(100, 60, False),
          flow_outcome(100, 0, True),
          flow_outcome(100, 101, True),
          ripple_result(tx(amount=iou(100),
                           flags=TF["partial"]),
                        "tesSUCCESS", 60)[1],
          preflight(tx(amount=iou(100), send_max=iou(60))),
          preflight(tx(amount=mpt(100), send_max=mpt(60)))])
    case("ripple_delivermin_and_retry_mapping",
         ["tecPATH_PARTIAL", "tesSUCCESS", "tecPATH_DRY",
          "tecINTERNAL"],
         [ripple_result(tx(amount=iou(100), flags=TF["partial"],
                           deliver_min=iou(70)),
                        "tesSUCCESS", 60)[0],
          ripple_result(tx(amount=iou(100), flags=TF["partial"],
                           deliver_min=iou(60)),
                        "tesSUCCESS", 60)[0],
          ripple_result(tx(amount=iou(100)), "terNO_LINE",
                        0)[0],
          ripple_result(tx(amount=iou(100)), "tecINTERNAL",
                        0)[0]])
    case("ripple_freeze_and_no_ripple",
         ["terNO_LINE", "terNO_LINE", "terNO_LINE",
          "terNO_RIPPLE", "tesSUCCESS"],
         [check_freeze(dst_global=True),
          check_freeze(line_freeze=True),
          check_freeze(deep_freeze=True),
          check_no_ripple(True, True),
          can_transfer_iou("ISS", "ISS", "DST", True, True)])
    case("mpt_auth_cantransfer_deposit_order",
         ["tecNO_AUTH", "tecOBJECT_NOT_FOUND",
          "tecNO_PERMISSION", "tesSUCCESS"],
         [mpt_payment(tx(amount=mpt(100)),
                      src_auth="tecNO_AUTH",
                      dst_auth="tecNO_AUTH")[0],
          mpt_payment(tx(amount=mpt(100)),
                      can_transfer="tecOBJECT_NOT_FOUND")[0],
          mpt_payment(tx(amount=mpt(100)),
                      dst_flags=LSF["deposit_auth"])[0],
          mpt_payment(tx(amount=mpt(100)),
                      dst_flags=LSF["deposit_auth"],
                      preauthed=True)[0]])
    case("mpt_freeze_holder_vs_issuer",
         ["tecLOCKED", "tesSUCCESS", "tesSUCCESS"],
         [mpt_payment(tx(amount=mpt(100)), frozen=True)[0],
          mpt_payment(tx(amount=mpt(100, issuer="SRC")),
                      frozen=True,
                      rate=2000000000)[0],
          mpt_payment(tx(amount=mpt(100, issuer="DST")),
                      frozen=True,
                      rate=2000000000)[0]])
    case("mpt_transfer_rate_partial",
         ["tecPATH_PARTIAL", 50, "tecPATH_PARTIAL",
          "tesSUCCESS"],
         [mpt_payment(tx(amount=mpt(100), send_max=mpt(100)),
                      rate=2000000000)[0],
          mpt_payment(tx(amount=mpt(100), send_max=mpt(100),
                         flags=TF["partial"]),
                      rate=2000000000)[2],
          mpt_payment(tx(amount=mpt(100), send_max=mpt(100),
                         flags=TF["partial"],
                         deliver_min=mpt(60)),
                      rate=2000000000)[0],
          mpt_payment(tx(amount=mpt(100), send_max=mpt(200)),
                      rate=2000000000)[0]])
    case("mpt_delivered_amount_fix_gate",
         [50, None, None],
         [mpt_payment(tx(amount=mpt(100), send_max=mpt(100),
                         flags=TF["partial"]),
                      rate=2000000000)[1],
          mpt_payment(tx(amount=mpt(100), send_max=mpt(100),
                         flags=TF["partial"]),
                      rate=2000000000,
                      rules=dict(ALL_RULES,
                                 fix_mpt_delivered=False))[1],
          mpt_payment(tx(amount=mpt(100)))[1]])
    case("mpt_accountsend_result_mapping",
         ["tecPATH_PARTIAL", "tecPATH_PARTIAL", "tecNO_AUTH"],
         [mpt_payment(tx(amount=mpt(100)),
                      send_result="tecINSUFFICIENT_FUNDS")[0],
          mpt_payment(tx(amount=mpt(100)),
                      send_result="tecPATH_DRY")[0],
          mpt_payment(tx(amount=mpt(100)),
                      send_result="tecNO_AUTH")[0]])
    case("delete_destination_interaction",
         ["tecNO_DST", "tecDST_TAG_NEEDED", "tecNO_PERMISSION",
          "tesSUCCESS"],
         [delete_destination(dst_exists=False),
          delete_destination(dst_flags=LSF["require_dest_tag"]),
          delete_destination(dst_flags=LSF["deposit_auth"]),
          delete_destination(dst_flags=LSF["deposit_auth"],
                             preauthed=True)])
    case("exact_result_codes",
         [-397, -393, -299, -298, -297, -288, -287, -286,
          -285, -284, -278, -276, -275, -273, -193, -192,
          -94, -90, 0, 101, 104, 124, 125, 128, 134, 135,
          139, 143, 144, 148, 159, 160, 192, 193, 198],
         [CODES[k] for k in
          ["telBAD_PATH_COUNT", "telNO_DST_PARTIAL",
           "temMALFORMED", "temBAD_AMOUNT", "temBAD_CURRENCY",
           "temBAD_SEND_XRP_LIMIT", "temBAD_SEND_XRP_MAX",
           "temBAD_SEND_XRP_NO_DIRECT",
           "temBAD_SEND_XRP_PARTIAL", "temBAD_SEND_XRP_PATHS",
           "temDST_NEEDED", "temINVALID_FLAG", "temREDUNDANT",
           "temDISABLED", "tefEXCEPTION", "tefINTERNAL",
           "terNO_LINE", "terNO_RIPPLE", "tesSUCCESS",
           "tecPATH_PARTIAL", "tecUNFUNDED_PAYMENT", "tecNO_DST",
           "tecNO_DST_INSUF_XRP", "tecPATH_DRY", "tecNO_AUTH",
           "tecNO_LINE", "tecNO_PERMISSION", "tecDST_TAG_NEEDED",
           "tecINTERNAL", "tecEXPIRED", "tecINSUFFICIENT_FUNDS",
           "tecOBJECT_NOT_FOUND", "tecLOCKED",
           "tecBAD_CREDENTIALS", "tecNO_DELEGATE_PERMISSION"]])
    digest = hashlib.sha256(json.dumps(
        CONSTANTS, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
    case("constants_canonical_sha256_full",
         EXPECTED_CONSTANTS_SHA256, digest)
    overall = all(c["pass"] for c in CASES)
    print(json.dumps({"cases": CASES,
                      "constants_canonical_sha256": digest,
                      "overall_pass": overall, "pinned_commit": PIN},
                     indent=2, sort_keys=True))
    print(f"HARNESS {'PASS' if overall else 'FAIL'}: "
          f"{sum(c['pass'] for c in CASES)}/{len(CASES)} cases passed",
          file=sys.stderr)
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main())
