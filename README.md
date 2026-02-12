# Bitcoin Puzzle Worker

Distributed GPU worker for the Bitcoin Puzzle scratch-off ticket system.
Fetches work tickets from a central server, scans key ranges using BitCrack (CUDA),
and submits proof-of-work results.

## Requirements

- **Python 3.10+**
- **NVIDIA GPU** with CUDA support
- **cuBitCrack** — download from [BitCrack releases](https://github.com/brichard19/BitCrack/releases)

## Quick Install

```bash
# From GitHub (recommended)
pip install git+https://github.com/the0rchid/scratch-off-worker.git

# From .whl file
pip install puzzle_worker-1.0.0-py3-none-any.whl
```

Or install from source:

```bash
pip install .
```

## Setup

1. **Install the package** (see above)
2. **Download cuBitCrack** and place it somewhere accessible (e.g. same directory, or on PATH)
3. **Ensure CUDA drivers** are installed for your GPU

## Usage

After installing, a `puzzle-worker` command is available:

```bash
# Basic usage — connect to default server and run indefinitely
puzzle-worker --bitcrack ./cuBitCrack.exe

# Run a specific number of tickets
puzzle-worker --loops 10

# Custom server, worker ID and puzzle number
puzzle-worker --server https://scratchoff.chaoscorestorm.com --puzzle 71 --worker-id my-gpu-rig

# Or run as a Python module
python -m puzzle_worker --bitcrack ./cuBitCrack.exe
```

### All Options

| Flag | Default | Description |
|------|---------|-------------|
| `--server` | `https://scratchoff.chaoscorestorm.com` | Ticket server URL |
| `--puzzle` | `71` | Puzzle number to work on |
| `--bitcrack` | `cuBitCrack.exe` / `cuBitCrack` | Path to cuBitCrack executable (auto-detects OS) |
| `--worker-id` | `<hostname>-<pid>` | Worker identifier |
| `--loops` | `0` (infinite) | Number of tickets to process |
| `--retry-delay` | `10` | Seconds to wait between retries on error |

### Environment Variables

All defaults can also be set via environment variables:

| Variable | Description |
|----------|-------------|
| `PUZZLE_SERVER` | Server URL |
| `PUZZLE_NUMBER` | Puzzle number |
| `PUZZLE_BITCRACK` | Path to cuBitCrack |

```bash
# Example: set defaults via environment
export PUZZLE_SERVER=http://192.168.1.50:9000
export PUZZLE_BITCRACK=/opt/bitcrack/cuBitCrack
puzzle-worker
```

## How It Works

1. Worker requests a **ticket** (key range) from the server
2. Runs **cuBitCrack** to scan the range on GPU (~300+ MKey/s)
3. Finds 3 **challenge addresses** (proof-of-work) embedded in each ticket
4. **Submits** the challenge private keys back to the server as proof the range was scanned
5. If the **puzzle target address** is found, it is reported immediately
6. Repeats until stopped or `--loops` limit reached

## Troubleshooting

**cuBitCrack not found**
- Ensure the path is correct: `--bitcrack /path/to/cuBitCrack.exe`
- On Linux, make it executable: `chmod +x cuBitCrack`

**Cannot reach server**
- Check the server URL and network connectivity
- The server's `/health` endpoint should return `200 OK`

**CUDA errors**
- Ensure NVIDIA drivers are installed: `nvidia-smi`
- CUDA toolkit must match BitCrack's build version

## Platform Support

| Platform | Status | Notes |
|----------|--------|-------|
| **Windows** | Full | Default binary: `cuBitCrack.exe` |
| **Linux** | Full | Default binary: `cuBitCrack` (NVIDIA GPU + CUDA drivers required) |
| **macOS** | Partial | Apple dropped CUDA — use `clBitCrack` (OpenCL) via `--bitcrack clBitCrack` |
