
"""Local Ganache connector for the AgriSolutions prototype."""
import os
import json
import hashlib
from pathlib import Path

from dotenv import load_dotenv
from web3 import Web3

load_dotenv()
BASE = Path(__file__).parent
DEFAULT_RPC = "http://127.0.0.1:7545"


def _connect():
    rpc = os.getenv("GANACHE_RPC_URL", DEFAULT_RPC).strip()
    w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={"timeout": 10}))

    if not w3.is_connected():
        raise RuntimeError(
            f"Cannot connect to Ganache at {rpc}. "
            "Make sure Ganache Desktop is running."
        )

    if len(w3.eth.accounts) == 0:
        raise RuntimeError("Ganache returned no accounts.")

    # Ganache's local development accounts are unlocked.
    w3.eth.default_account = w3.eth.accounts[0]
    return w3


def chain_status():
    try:
        w3 = _connect()
        return {
            "connected": True,
            "chain_id": w3.eth.chain_id,
            "message": (
                f"Connected to local Ganache. "
                f"Account: {w3.eth.default_account}"
            ),
        }
    except Exception as e:
        return {
            "connected": False,
            "chain_id": None,
            "message": str(e),
        }


def _contract():
    w3 = _connect()
    address = os.getenv("AGRISOLUTIONS_CONTRACT_ADDRESS", "").strip()
    abi_path = BASE / "contract_abi.json"

    if not address:
        raise RuntimeError(
            "AGRISOLUTIONS_CONTRACT_ADDRESS is missing from .env."
        )

    if not abi_path.exists():
        raise RuntimeError(
            "contract_abi.json is missing. Deploy the Solidity contract "
            "and save its ABI first."
        )

    abi = json.loads(abi_path.read_text(encoding="utf-8"))
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(address),
        abi=abi,
    )

    if w3.eth.get_code(contract.address) in (b"", b"\x00"):
        raise RuntimeError(
            "No contract code found at the configured address. "
            "Check the deployment address."
        )

    return w3, contract


def _send(function):
    w3, _ = _contract()
    account = w3.eth.default_account

    tx_hash = function.transact({
        "from": account,
        "gas": 1_000_000,
    })

    receipt = w3.eth.wait_for_transaction_receipt(
        tx_hash, timeout=120
    )

    if receipt.status != 1:
        raise RuntimeError("Blockchain transaction reverted.")

    return tx_hash.hex()


def register_on_chain(batch_id, crop, quantity, farmer):
    try:
        _, contract = _contract()
        digest = hashlib.sha256(
            f"{batch_id}|{crop}|{quantity}|{farmer}".encode()
        ).hexdigest()

        tx = _send(
            contract.functions.registerBatch(
                str(batch_id),
                str(crop),
                int(float(quantity) * 1000),
                str(farmer),
                bytes.fromhex(digest),
            )
        )
        return tx, "Confirmed on local Ganache blockchain."
    except Exception as e:
        return "", f"Local-only registration (no blockchain transaction): {e}"


def transfer_on_chain(batch_id, new_owner):
    try:
        _, contract = _contract()
        tx = _send(
            contract.functions.transferBatch(
                str(batch_id), str(new_owner)
            )
        )
        return tx, "Ownership transfer confirmed on local Ganache."
    except Exception as e:
        return "", f"Local demo transfer only (no blockchain transaction): {e}"


def confirm_on_chain(batch_id, actor):
    try:
        _, contract = _contract()
        tx = _send(
            contract.functions.confirmDelivery(str(batch_id))
        )
        return tx, "Delivery confirmation recorded on local Ganache. No funds transferred."
    except Exception as e:
        return "", f"Local demo delivery only (no blockchain transaction): {e}"
