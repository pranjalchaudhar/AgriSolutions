# AgriSolutions — BFE lab prototype

A Streamlit + SQLite prototype that demonstrates all nine phases of the proposed agricultural supply-chain project. It runs in local-demo mode without credentials. Ganache blockchain transactions are enabled after the smart contract is deployed and `.env` is configured.

## 1. Requirements

- Windows 10/11
- Python 3.10 or 3.11 recommended
- Ganache Desktop for local blockchain transactions
- Internet access for package installation
- AWS credentials only if using S3 cloud storage

## 2. Install and run (Windows PowerShell)

Open this folder in VS Code, then run:

```powershell
conda create -n agrisolutions python=3.10
conda activate agrisolutions
python -m pip install --upgrade pip
pip install -r requirements.txt
python -m pip install boto3
python -m streamlit run app.py
```

If you already have the `agrisolutions` environment, activate it instead of creating it again:

```powershell
conda activate agrisolutions
python -m pip install -r requirements.txt
python -m pip install boto3
python -m streamlit run app.py
```

The app opens at `http://localhost:8501`. Local mode works without blockchain or AWS setup.

## 3. Quick demo sequence

1. Open **1. Farmer Registration** and register a tomato batch.
2. Download the QR PNG from the success message or open **2. Batch & QR**.
3. Open **6. Buyer Orders** and place an order.
4. Open **7. Logistics Tracking** and add `In transit`, then `Delivered` updates.
5. Open **8. Smart Contracts** to try transfer/delivery workflows.
6. Open **9. Consumer Traceability**, enter the batch ID from the QR, and show the history.
7. Open **5. AI Forecasting**. The included values are illustrative demo data, not live market prices.

## 4. Ganache blockchain setup

Ganache runs a local Ethereum-compatible blockchain network. The default RPC endpoint is `http://127.0.0.1:7545`. The application uses direct JSON-RPC communication with Ganache.

### Deploy the contract through Remix

1. Open [https://remix.ethereum.org/](https://remix.ethereum.org/) and create `AgriSupplyChain.sol`.
2. Paste the code from `contracts/AgriSupplyChain.sol`.
3. In Solidity Compiler, select compiler `0.8.20` or compatible `0.8.x`, compile.
4. In Deploy & Run, connect Remix to the same local Ganache network using an appropriate local provider.
5. Deploy `AgriSupplyChain` and confirm the transaction in Ganache.
6. Copy the deployed contract address into `.env` as `AGRISOLUTIONS_CONTRACT_ADDRESS`.
7. Ensure `GANACHE_RPC_URL` in `.env` matches your Ganache RPC endpoint.
8. The application uses an unlocked Ganache account for transactions. No private key is required by the direct JSON-RPC connector.
9. Restart Streamlit.

Example `.env` configuration:

```env
GANACHE_RPC_URL=http://127.0.0.1:7545
AGRISOLUTIONS_CONTRACT_ADDRESS=YOUR_DEPLOYED_CONTRACT_ADDRESS

AWS_ACCESS_KEY_ID=
AWS_SECRET_ACCESS_KEY=
AWS_REGION=ap-southeast-2
S3_BUCKET_NAME=agri-s3-solutions
```

**Security:** `.env` and AWS credentials must not be committed to a public repository. This contract is an academic demo, not audited production code. Never use real funds.

## 5. What is implemented vs. simulated

- Farmer registration, SQLite records, batch IDs, QR generation, buyer orders, shipment events, consumer lookup: implemented locally.
- Ganache registration/transfer/delivery: real local blockchain transactions when RPC, deployed contract address, and an available authorized Ganache account are correctly configured. Otherwise the application can operate in local-demo mode.
- AI: a simple scikit-learn regression over illustrative values; replace with a real historical dataset for valid forecasting.
- Cloud: AWS S3 integration when configured, with local storage fallback.
- GPS: manually entered shipment location, not live GPS.
- Payment: delivery status only; no funds move.

## 6. Troubleshooting

- `streamlit` not recognized: activate the `agrisolutions` environment and run `python -m streamlit run app.py`.
- `ModuleNotFoundError: boto3`: run `python -m pip install boto3` in the active environment.
- Ganache connection fails: check that Ganache Desktop is running and the RPC endpoint is `http://127.0.0.1:7545`.
- Blockchain transaction fails: check the Ganache RPC URL, deployed contract address, contract configuration, available Ganache accounts, and contract authorization.
- If blockchain setup takes too long, demonstrate the complete local workflow, clearly label blockchain records as local-only, and show the deployed contract in Remix separately if available.
