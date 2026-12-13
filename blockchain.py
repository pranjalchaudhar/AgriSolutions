
"""AgriSolutions direct Ganache JSON-RPC connector.
Uses Python standard library only; no Web3.py required.
"""

import os
import json
import hashlib
import time
import urllib.request
import urllib.error
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE = Path(__file__).parent
DEFAULT_RPC = "http://127.0.0.1:7545"


def _rpc(method, params=None):
    rpc_url = os.getenv("GANACHE_RPC_URL", DEFAULT_RPC).strip()

    payload = json.dumps({
        "jsonrpc": "2.0",
        "method": method,
        "params": params or [],
        "id": 1
    }).encode("utf-8")

    request = urllib.request.Request(
        rpc_url,
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            result = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError(
            f"Cannot communicate with Ganache at {rpc_url}: {exc}"
        ) from exc

    if result.get("error"):
        error = result["error"]
        raise RuntimeError(error.get("message", str(error)))

    return result.get("result")


def _connect():
    chain_id = int(_rpc("eth_chainId"), 16)
    accounts = _rpc("eth_accounts")

    if not accounts:
        raise RuntimeError("Ganache returned no unlocked accounts.")

    return accounts[0], chain_id


def chain_status():
    try:
        account, chain_id = _connect()

        return {
            "connected": True,
            "chain_id": chain_id,
            "message": f"Connected to Ganache. Account: {account}"
        }

    except Exception as exc:
        return {
            "connected": False,
            "chain_id": None,
            "message": str(exc)
        }


def _contract_address():
    address = os.getenv(
        "AGRISOLUTIONS_CONTRACT_ADDRESS", ""
    ).strip()

    if not address:
        raise RuntimeError(
            "AGRISOLUTIONS_CONTRACT_ADDRESS is missing from .env"
        )

    if not address.startswith("0x") or len(address) != 42:
        raise RuntimeError("Invalid contract address in .env")

    code = _rpc("eth_getCode", [address, "latest"])

    if not code or code == "0x":
        raise RuntimeError(
            "No contract code found at this address. "
            "Check that Ganache is using the original workspace."
        )

    return address


def _word(value):
    return value.to_bytes(32, byteorder="big").hex()


def _encode_string(value):
    raw = value.encode("utf-8")
    padded_length = ((len(raw) + 31) // 32) * 32
    padded = raw.ljust(padded_length, b"\x00")

    return _word(len(raw)) + padded.hex()


def _encode_call(signature, arguments):
    # Ask the Ethereum JSON-RPC node for the Keccak-256 selector.
    selector = _rpc("web3_sha3", ["0x" + signature.encode().hex()])[:10]

    head = []
    tail = []
    offset = 32 * len(arguments)

    for arg_type, value in arguments:
        if arg_type == "string":
            encoded = _encode_string(str(value))
            head.append(_word(offset))
            tail.append(encoded)
            offset += len(encoded) // 2

        elif arg_type == "uint256":
            head.append(_word(int(value)))

        elif arg_type == "bytes32":
            raw = bytes.fromhex(value)
            if len(raw) != 32:
                raise ValueError("bytes32 value must be exactly 32 bytes")
            head.append(raw.hex())

        else:
            raise ValueError(f"Unsupported ABI type: {arg_type}")

    return selector + "".join(head) + "".join(tail)


def _send(signature, arguments):
    account, _ = _connect()
    address = _contract_address()

    data = _encode_call(signature, arguments)

    tx_hash = _rpc("eth_sendTransaction", [{
        "from": account,
        "to": address,
        "data": data,
        "gas": hex(1_000_000)
    }])

    # Wait for transaction confirmation.
    deadline = time.time() + 120

    while time.time() < deadline:
        receipt = _rpc("eth_getTransactionReceipt", [tx_hash])

        if receipt is not None:
            if int(receipt["status"], 16) != 1:
                raise RuntimeError("Blockchain transaction reverted.")

            return tx_hash

        time.sleep(1)

    raise RuntimeError(
        f"Transaction was submitted but not confirmed in time: {tx_hash}"
    )


def register_on_chain(batch_id, crop, quantity, farmer):
    try:
        digest = hashlib.sha256(
            f"{batch_id}|{crop}|{quantity}|{farmer}".encode("utf-8")
        ).hexdigest()

        tx = _send(
            "registerBatch(string,string,uint256,string,bytes32)",
            [
                ("string", str(batch_id)),
                ("string", str(crop)),
                ("uint256", int(float(quantity) * 1000)),
                ("string", str(farmer)),
                ("bytes32", digest)
            ]
        )

        return tx, "Confirmed on local Ganache blockchain."

    except Exception as exc:
        return "", f"Local-only registration (no blockchain transaction): {exc}"


def transfer_on_chain(batch_id, new_owner):
    try:
        tx = _send(
            "transferBatch(string,string)",
            [
                ("string", str(batch_id)),
                ("string", str(new_owner))
            ]
        )

        return tx, "Ownership transfer confirmed on local Ganache."

    except Exception as exc:
        return "", f"Local demo transfer only (no blockchain transaction): {exc}"


def confirm_on_chain(batch_id, actor):
    try:
        tx = _send(
            "confirmDelivery(string)",
            [("string", str(batch_id))]
        )

        return tx, (
            "Delivery confirmation recorded on local Ganache. "
            "No funds transferred."
        )

    except Exception as exc:
        return "", f"Local demo delivery only (no blockchain transaction): {exc}"


def get_batch_on_chain(batch_id):
    """Read a batch directly from the existing contract."""
    address = _contract_address()

    data = _encode_call(
        "getBatch(string)",
        [("string", str(batch_id))]
    )

    result = _rpc("eth_call", [{
        "to": address,
        "data": data
    }, "latest"])

    return result
