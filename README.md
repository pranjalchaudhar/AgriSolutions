# AgriSolutions — BFE lab prototype

A Streamlit + SQLite prototype that demonstrates all nine phases of the proposed agricultural supply-chain project. It runs in local-demo mode without credentials. Polygon Amoy writes are enabled only after a contract is deployed and `.env` is configured.

## 1. Requirements
- Windows 10/11
- Python 3.10 or 3.11 recommended
- Internet access for package installation and Polygon Amoy transactions
- A dedicated test wallet and test POL only if deploying on-chain

## 2. Install and run (Windows PowerShell)
Open this folder in VS Code, then run:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

If PowerShell blocks environment activation, use Command Prompt instead:

```bat
py -3.11 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

The app opens at `http://localhost:8501`. Local mode works without blockchain setup.

## 3. Quick demo sequence
1. Open **1. Farmer Registration** and register a tomato batch.
2. Download the QR PNG from the success message or open **2. Batch & QR**.
3. Open **6. Buyer Orders** and place an order.
4. Open **7. Logistics Tracking** and add `In transit`, then `Delivered` updates.
5. Open **8. Smart Contracts** to try transfer/delivery workflows.
6. Open **9. Consumer Traceability**, enter the batch ID from the QR, and show the history.
7. Open **5. AI Forecasting**. The included values are illustrative demo data, not live market prices.

## 4. Polygon Amoy setup
Polygon Amoy uses chain ID `80002`; its explorer is `https://amoy.polygonscan.com/`. Use Polygon's current official documentation to add the network and choose a currently supported RPC provider. Public RPC endpoints can change or be deprecated, so don't assume a historic endpoint will work.

### Deploy the contract through Remix
1. Open https://remix.ethereum.org/ and create `AgriSupplyChain.sol`.
2. Paste the code from `contracts/AgriSupplyChain.sol`.
3. In Solidity Compiler, select compiler `0.8.20` or compatible `0.8.x`, compile.
4. In Deploy & Run, select `Injected Provider - MetaMask`; switch MetaMask to Polygon Amoy and connect a dedicated test wallet.
5. Deploy `AgriSupplyChain` and confirm the testnet transaction.
6. Copy the deployed contract address into `.env` as `AGRISOLUTIONS_CONTRACT_ADDRESS`.
7. In Remix's compilation details, copy the ABI into a new root-level file named `contract_abi.json` as a JSON array.
8. Copy `.env.example` to `.env`; fill `POLYGON_AMOY_RPC_URL` using a supported RPC provider and `POLYGON_PRIVATE_KEY` with the private key of the dedicated test wallet that deployed the contract. Ensure it has test POL.
9. Restart Streamlit.

**Security:** `.env` and `contract_abi.json` must not be committed to a public repository if `.env` contains a private key. This contract is an academic demo, not audited production code. Never use real funds.

## 5. What is implemented vs. simulated
- Farmer registration, SQLite records, batch IDs, QR generation, buyer orders, shipment events, consumer lookup: implemented locally.
- Polygon registration/transfer/delivery: real transactions only when RPC, deployed contract, ABI, and a funded test wallet are correctly configured. Otherwise the UI explicitly says local-only.
- AI: a simple scikit-learn regression over illustrative values; replace with a real historical dataset for valid forecasting.
- Cloud: local uploads/reference placeholder only. Actual S3/IPFS integration is not configured.
- GPS: manually entered shipment location, not live GPS.
- Payment: delivery status only; no funds move.

## 6. Troubleshooting
- `streamlit` not recognized: activate `.venv` and run `python -m streamlit run app.py`.
- Polygon transaction fails: check chain ID 80002, current RPC endpoint, contract address, ABI, test POL, and that the configured wallet is authorized by the contract.
- If testnet setup takes too long, demonstrate the complete local workflow, clearly label blockchain records as local-only, and show the deployed contract in Remix/PolygonScan separately if available.
