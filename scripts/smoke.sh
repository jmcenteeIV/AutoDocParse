#!/bin/bash

set -e

echo "=== Health Check ==="
curl -s http://localhost:8000/health | jq .

echo ""
echo "=== Listing Test Fixtures ==="
ls -la tests/fixtures/ || echo "No fixtures yet"

echo ""
echo "=== Script complete ==="
