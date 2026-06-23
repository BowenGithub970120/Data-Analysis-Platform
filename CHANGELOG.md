# Changelog

All notable changes to the ART Data Analysis Platform.

## [3.0.1] - 2025-06-15

### Security
- Fixed CryptoJS AES ECB mode → CBC with Pkcs7 padding (art-screen-lock)
- Rotated weak VITE_LOCK_ENCRYPT_KEY to 256-bit key
- Added Redis password protection for development environment
- Changed Docker backend workers from 4→1 (in-memory rate limiter consistency)

### Fixed
- Backend .env loading: now loads `backend/.env` before project root `.env`
- Version consistency: unified to 3.0.1 across package.json, .env, VERSION file and Git tag
- Removed duplicate composable files (6 files in factor/composables/)
- Removed 16 empty DDD test stubs (all `pass` only)
- Removed package-lock.json (project uses pnpm)
- Cleaned up orphan root files (api_healthcheck.py, backtest-page.png, inventory.db)
- Removed duplicate market_insight.db from backend/database/data/
- Removed misplaced 库存管理.db from backend/services/

### Added
- VERSION file as single source of truth
- CHANGELOG.md for version history tracking
- .npmrc with package-manager=pnpm directive

---

## [1.0.0] - Earlier versions
- Initial platform release
- Multi-factor quantitative analysis
- Backtesting engine
- AI classifier integration
- Real-time market data
- Supabase auth integration
