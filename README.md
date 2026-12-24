# Hippie · DeFi Recovery Kit

Find forgotten on-chain positions and investigate ways to recover funds from protocols with unavailable frontends.

**Early MVP** · Free and open source · Read-only wallet checks

## Quick start

Requires Python 3.10+ and an internet connection. No additional packages or API keys.

1. Download the source from **Code → Download ZIP** and extract it.
2. Open a terminal in the extracted folder.
3. Run `python3 app.py` (macOS/Linux) or `py -3 app.py` (Windows).
4. Open http://127.0.0.1:8765/ if your browser does not open automatically.

Windows users can also run `Start.bat`. Keep the terminal open while using the app.

Paste public wallet addresses, choose your networks, and scan. Expand results to see contracts, estimated amounts, simulation status, and guidance. Export the report as JSON. [Russian instructions](README.ru.md) are available.

## Coverage

| Capability | Current support |
| --- | --- |
| Chains | Ethereum, Abstract, zkSync Era, Base, Arbitrum, Optimism, Linea, Polygon, BNB Chain |
| Wallets | Up to 100 public EVM addresses per queue |
| Asset discovery | Native balances and token index queries, with limited fallback |
| V2 liquidity | Reserve-share estimate; simulation for configured routers with sufficient existing allowance |
| ERC-4626 vaults | maxRedeem, previewRedeem and redeem simulation |
| Uniswap V3 | Enumerable position NFT ownership checks on selected chains |
| StakingRewards | Manually provided contract addresses |
| Myriad on Abstract | Supported USDC.e market claims and trace-based payout verification |

The app does not sign, broadcast, or approve any transaction. Supported successful simulations may provide unsigned call data for independent review. It does not search for every smart-account relationship, bridge, lending market or custom protocol.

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
