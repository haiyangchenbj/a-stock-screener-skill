# Contributing to A-Stock Screener

Thank you for your interest in contributing!

## How to Contribute

### Reporting Issues

- Search existing issues before creating a new one
- Include clear steps to reproduce the problem
- Specify your Python version, OS, and akshare version

### Adding New Scoring Dimensions

1. Add the scoring function in `scripts/screener_engine.py` under the Layer 2 section
2. Integrate into the total score calculation
3. Update the tier thresholds if needed
4. Update `SKILL.md` with the new dimension description

### Adding New Data Sources

1. Test the akshare API first: ensure it works in common network environments
2. Add the fetch call in `fetch_all_data()`
3. Add rate limiting (`time.sleep()`) if fetching per-stock data
4. Update column normalization if needed

### Adding Push Channels

1. Create `scripts/send_<channel>.py` following existing patterns
2. Implement `push_signal(content, webhook_url, secret)` function
3. Add the adapter config to `scripts/init_config.py`
4. Update `SKILL.md` push section

### Customizing Industry Lists

Edit the `industries` section in `a-stock-screener-config.json`:
- `growth`: Industries with policy support and high growth potential
- `stable`: Mature industries with proven demand
- `pressured`: Industries facing regulatory headwinds
- `excluded`: Industries with fundamentally different financial models

### Code Style

- Python 3.8+ compatible
- UTF-8 encoding
- Use `urllib.request` for HTTP calls in push scripts (zero extra dependencies)
- Chinese variable names acceptable for business-domain logic
- English for technical infrastructure and comments

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
