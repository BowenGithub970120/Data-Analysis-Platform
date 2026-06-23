/**
 * Dataease Docker management script
 *
 * Usage:
 *   node scripts/dataease.cjs up      — Start Dataease containers (detached)
 *   node scripts/dataease.cjs down    — Stop and remove Dataease containers
 *   node scripts/dataease.cjs status  — Show container status
 *   node scripts/dataease.cjs logs    — Follow Dataease logs
 *   node scripts/dataease.cjs pull    — Pull Docker images (first-time setup)
 */

const { execSync } = require('child_process')
const path = require('path')

const composeFile = path.resolve(__dirname, '../docker/dataease/docker-compose.yml')
const command = process.argv[2] || 'status'

// Detect compose command: "docker compose" (v2 plugin) or "docker-compose" (standalone)
function getComposeCmd() {
  try {
    execSync('docker compose version', { stdio: 'pipe' })
    return 'docker compose'
  } catch {
    try {
      execSync('docker-compose version', { stdio: 'pipe' })
      return 'docker-compose'
    } catch {
      console.error('Error: docker-compose not found. Please install Docker Compose.')
      process.exit(1)
    }
  }
}

const composeCmd = getComposeCmd()

function run(cmd) {
  try {
    execSync(cmd, { stdio: 'inherit' })
  } catch {
    console.error(`Command failed: ${cmd}`)
    process.exit(1)
  }
}

function checkDocker() {
  try {
    execSync('docker ps', { stdio: 'pipe' })
  } catch {
    console.error('Error: Docker is not running. Please start Docker Desktop first.')
    process.exit(1)
  }
}

switch (command) {
  case 'up':
    checkDocker()
    console.log('\nStarting Dataease containers...')
    run(`${composeCmd} -f "${composeFile}" up -d`)
    console.log('\nDataease is starting at http://localhost:8100')
    console.log('First run may take 1-2 minutes for MySQL init + Flyway migration.')
    console.log('Use "pnpm dataease:logs" to monitor progress.\n')
    break

  case 'down':
    checkDocker()
    console.log('\nStopping Dataease containers...')
    run(`${composeCmd} -f "${composeFile}" down`)
    console.log('Dataease stopped.\n')
    break

  case 'status':
    checkDocker()
    run(`${composeCmd} -f "${composeFile}" ps`)
    break

  case 'logs':
    checkDocker()
    run(`${composeCmd} -f "${composeFile}" logs -f`)
    break

  case 'pull':
    checkDocker()
    console.log('\nPulling Dataease Docker images (first time may take several minutes)...\n')
    run(`${composeCmd} -f "${composeFile}" pull`)
    console.log('\nImages pulled successfully.\n')
    break

  default:
    console.log('Usage: node scripts/dataease.cjs [up|down|status|logs|pull]')
    process.exit(1)
}
