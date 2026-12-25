# Hippie · DeFi Recovery Kit

Find forgotten on-chain positions and investigate ways to recover funds from protocols with unavailable frontends.

**Early MVP** · Free and open source · Read-only scanning · Optional wallet recovery

## Quick start

Requires Python 3.10+ and an internet connection. No API keys required. If Python cannot verify HTTPS certificates, run `python3 -m pip install -U certifi` and restart. The app loads installed certifi automatically unless SSL_CERT_FILE is set.

1. Download the source from **Code → Download ZIP** and extract it.
2. Open a terminal in the extracted folder.
3. Run `python3 app.py` (macOS/Linux) or `py -3 app.py` (Windows).
4. Open http://127.0.0.1:8765/ if your browser does not open automatically.

Windows users can also run `Start.bat`. Keep the terminal open while using the app.

Paste public wallet addresses, choose your networks, and scan. Expand results to see contracts, estimated amounts, simulation status, and guidance. Export the report as JSON. [Russian instructions](README.ru.md) are available.

## Search modes

Quick checks supported contracts directly. These include StakeLand, Fuel Points Phase 1 deposits on Ethereum (ETH and 26 selected ERC-20 assets), Arbswap on Arbitrum (up to 500 pairs), selected Stargate pools and farms, Aave supplies and variable debt, Euler collateral, controllers and rEUL balances, Symbiotic default collateral registry, ether.fi and Lido liquid-staking receipts, and Veranta avUSDC vault and AVNT staking including rewards on Base. Pendle indexed markets are verified against token balances, with estimated LP underlying shares and independently queried market rewards. Abstract also runs discovery in Quick mode.

Deep is the default, with all 25 networks selected. It adds token and NFT discovery, history, possible farm and StakingRewards deposits (unverified interfaces), up to 2,000 Euler vaults and up to 500 Symbiotic active vaults per supported network, and a bounded search of closed Pendle markets. Partial scan warnings and caps matter: no universal interface exists for finding every deposit, and custom contracts or unavailable indexes can be missed. Active Symbiotic vaults do not include queued withdrawals or every vault architecture. Liquid-staking receipts are wallet holdings, not extra deposits. Dollar estimates from DefiLlama use token addresses and can be missing. Historical interactions alone do not count as positions.

Pendle receives the public wallet address. Optionally set DEBANK_ACCESS_KEY in your local environment for a separate DeBank Pro report on supported chains. This sends public addresses to DeBank and may consume paid API credits on each scan. External results can overlap direct checks. Keep your key out of reports and source control.

## Coverage

Fuel checks the verified Ethereum pre-deposit proxy ledger directly and simulates a withdrawal back to the scanned wallet for nonzero deposits. A successful call does not verify a transfer. Fuel Ignition (FuelVM) itself is not scanned. Asset list is from [Fuel Labs verified assets](https://github.com/FuelLabs/verified-assets/blob/main/ASSETS.md) and its [Phase 1 announcement](https://paragraph.com/@fuel-labs-2/introducing-the-fuel-points-program).

| Capability | Current support |
| --- | --- |
| Chains | 25 networks listed in engine.py. Protocol support varies by network. |
| Wallets | Up to 100 public EVM addresses per queue |
| Asset discovery | Native balances and token index queries, with limited fallback |
| Aave V3 | 270 selected reserves across 19 networks (address book 4.44.22, see NOTICE-Aave.txt). Checks underlying asset and account debt before simulating a withdrawal to the same address. |
| V2 liquidity | Reserve-share estimate; simulation for configured routers with sufficient existing allowance |
| ERC-4626 vaults | maxRedeem, previewRedeem and redeem simulation |
| Uniswap V3 | Enumerable position NFT ownership checks on selected chains |
| StakingRewards | Manually provided contracts and up to 80 historical contract candidates in Deep mode |
| Myriad on Abstract | Supported USDC.e market claims and trace-based payout verification |

Scanning is read-only. For explicitly supported recovery routes, an injected wallet can submit user-confirmed transactions directly. The Python server never signs or broadcasts transactions. Other successful simulations may provide unsigned call data for independent review. It does not search for every smart-account relationship, bridge, lending market or custom protocol.

The selected aToken addresses, underlying assets and decimals in `aave.json` come from [Aave Address Book](https://github.com/bgd-labs/aave-address-book/tree/main/src). A supply balance is not a withdrawal guarantee. See [Aave withdrawals](https://aave.com/help/supplying/withdraw-tokens). Other supported protocols are described above. Unknown token balances may include unrecognized receipt tokens.

The main scan tries independent RPC providers after connection errors and checks chain IDs. Soneium and BOB each have four built-in endpoints. A successful fallback becomes the preferred endpoint for the current scan. Custom RPC overrides are exclusive. The Myriad subscan uses its own Abstract RPC path. Index fallbacks check alternate token balances on Blockscout-style networks, then up to 1,000 or 100 recent blocks. The scan inspects at most 100 token candidates per address and chain, prioritizing manual and known contracts.

## In-app recovery · verified routes

Each detected position now shows whether it has a configured recovery route or requires manual review. Known protocols include curated interface/documentation links. Unknown tokens and candidates never supply transaction targets or links. The former Arbswap site is deliberately not linked.

Select **Simulate withdrawal** (or **Simulate claim**) to obtain a fresh read-only quote. The supported single-call routes are:

| Protocol | In-app action |
| --- | --- |
| StakeLand (Ethereum) | Unstake sMEME principal using an empty reward proof array; does not claim pending rewards. Check rewards first. |
| Fuel Points Phase 1 (Ethereum) | Withdraw supported legacy deposits to the scanned owner; not FuelVM. |
| Symbiotic (Ethereum) | Withdraw default collateral from factory-registered contracts; excludes vault epoch queues. |
| Aave V3 | Withdraw registered supply only when the account has no debt. |
| Sky sUSDS and Veranta avUSDC | Redeem currently available shares in the two known ERC-4626 vaults. |
| Veranta (Base) | Claim AVNT rewards; does not unstake the principal. |
| Stargate V1 (Avalanche) | Instant local USDC redemption from the documented pool 1; full nonzero return required. |
| Arbswap (Arbitrum) | Existing two-step assisted exit for the WETH/USDC.e pair below. |

The browser constructs the exact call from known route parameters, verifies the account and network, rechecks balances and runs a fresh wallet-RPC simulation before asking for a separate signature. No arbitrary calldata, unlimited approvals, third-party recipient or server-side signing. Quotes expire after two minutes. Review the wallet's transfer preview, network gas and any warnings. A successful call is not a guarantee of balance changes or settlement. The app records submission tracking in local storage and verifies matching transaction receipt and expected ERC-20 transfer events when possible; native ETH receipts require independent payout verification. Do not retry unknown or pending submissions.

Pendle (including reward-call estimates), Euler, liquid staking queues, other LPs/farms, and Myriad can still require the official interface or manual contract review. Unknown interfaces cannot be treated as trustworthy simply because a simulated call succeeds. This is intentionally not a universal signing engine.

Sources: [StakeLand unstake transaction](https://etherscan.io/tx/0x3b8d92c3de2cebddce4376e1d7304b34b082372b34d16af6a9bcc6cbed79697b), [Symbiotic contracts](https://github.com/symbioticfi/core), [Stargate V1 deployed addresses](https://stargateprotocol.gitbook.io/stargate/developers/contract-addresses/mainnet), [Stargate router](https://github.com/stargate-protocol/stargate/blob/main/contracts/Router.sol), and the registry sources above.

## Arbswap assisted exit

The English interface includes **Recover funds** for the Arbitrum One WETH / USDC.e pair only. It checks the [documented V2 factory and router](https://docs.arbswap.io/arbswap/contracts/smart-contracts), token order, LP balance, reserves and allowance.

1. Scan the owner address on Arbitrum One. Open the result and select Recover funds.
2. Connect an injected EIP-1193 wallet (Rabby or MetaMask, discovered through EIP-6963 or the legacy provider). Use the browser where the extension is installed. No seed phrase is needed.
3. Review the exact ALP approval and confirm it in the wallet if required. The app checks the receipt and refreshes the withdrawal simulation.
4. Review the minimum WETH and USDC.e amounts and your own recipient address. Press Remove liquidity, then confirm separately in the wallet.
5. The app checks the transaction and receipt against the known pair, router and transfer events. It reports the amounts received only when the expected transfers are verified.

No application fee or intermediate wallet is used. Network gas is charged by the wallet. The browser independently reconstructs the calldata, checks account/chain/balance/allowance and calls the wallet's RPC for a latest-state simulation before requesting each transaction. The wallet chooses the gas settings and must show the expected transfers. A pending hash (or unknown submission marker) is stored locally to avoid accidental resubmission. If a transaction was replaced, enter the replacement hash from wallet activity. Never clear tracking before checking pending activity. Manual Arbiscan instructions remain available.

- Zero allowance runs an exact LP approval simulation. A partial allowance requires manual review.
- Sufficient allowance runs a full removeLiquidity simulation back to the scanned wallet. Minimums use 99.5% of the reserve estimate, rounded down. The contract deadline is ten minutes from the check. The UI expires the reviewed inputs after three minutes. A pending transaction remains trackable.
- Fees are approximate for the current step. Review transfers and permissions independently before signing. A simulated RPC response cannot guarantee settlement. Refresh after any change.

## Safety and privacy

- Never enter private keys or recovery phrases.
- The server binds to localhost. Do not expose it directly to the internet.
- External RPC, explorer and protocol API providers can see queried public addresses.
- Token discovery and history are incomplete when provider indexes fail or limits are reached. Empty results do not prove that no funds remain.
- Contract names and interface responses can be spoofed. A successful call simulation is not proof of a safe payout. Independently validate the contract, chain, recipient and balance changes before signing anything.
- This is experimental software that has not undergone an independent security audit.

## Development

```sh
python3 -m unittest
```

The Python standard library handles requests and the local web server. The UI uses HTML and JavaScript. Chain configuration and protocol checks live in `engine.py`; Myriad discovery and trace analysis live in `abstract.py`. Use the `RPC_<chain ID>` environment variable to override a network's RPC URL.

Contributions are welcome, especially independently verified protocol adapters, discovery fallbacks, and reproducible test cases. Please redact wallet addresses and other personal data in issue reports.

## License

Apache License 2.0. See [LICENSE](LICENSE).

### Portfolio discovery

Eight networks are selected by default. You can also enter just the portal address. The scanner checks Abstract delegation and up to 20 native transfer counterparties against the AGW registry. Up to three candidates per input are scanned separately. A transfer does not prove ownership. Never use a candidate as proof of withdrawal rights.

The StakeLand check reads [sMEME](https://www.stakeland.com/about) directly and estimates value from a DefiLlama MEME quote no older than an hour. Rewards and unstake simulation are excluded. NFT transfer candidates are checked by ownerOf or ERC-1155 balance when identified. An NFT can also represent a V3 position. Off-chain points and unsupported protocols may be missing.

Main interaction history covers up to three pages. Token transfer discovery and Routescan fallback on Ethereum cover up to five pages per feed. RPCs and explorers see public addresses. DefiLlama receives only the MEME token identifier. AGW constants follow @abstract-foundation/agw-client 1.12.3.

Optional browser regression tests: install Python Playwright, install Chromium with `python -m playwright install chromium`, then run `python wallet_browser_test.py`. Tests use simulated injected providers and never submit real transactions.
