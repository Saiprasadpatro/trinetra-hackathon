# Trinetra Smart Perimeter Defence System - Makefile
# Quick commands for hackathon development and deployment

.PHONY: help up down restart logs clean status backend frontend database simulate test-api db-shell db-reset install-deps

# Default target
help:  ## Show this help message
	@echo "🛡️  Trinetra - Smart Perimeter Defence System"
	@echo "================================================"
	@echo "Available commands:"
	@echo ""
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo ""
	@echo "Quick Start: make up && make simulate"

# System Management
up:  ## Start all services (database, MQTT, backend, frontend)
	@echo "🚀 Starting Trinetra system..."
	docker-compose -f infra/docker-compose.yml up -d
	@echo "✅ Services started!"
	@echo "   Frontend: http://localhost:3000"
	@echo "   API Docs: http://localhost:8000/docs"
	@echo "   Database: localhost:5432"
	@echo ""
	@echo "Next: Run 'make simulate' to start track generation"

down:  ## Stop all services
	@echo "🛑 Stopping Trinetra system..."
	docker-compose -f infra/docker-compose.yml down
	@echo "✅ All services stopped"

restart:  ## Restart all services
	@echo "🔄 Restarting Trinetra system..."
	docker-compose -f infra/docker-compose.yml restart
	@echo "✅ Services restarted"

logs:  ## View logs from all services
	docker-compose -f infra/docker-compose.yml logs -f

status:  ## Check status of all services
	@echo "📊 Service Status:"
	@docker-compose -f infra/docker-compose.yml ps

# Individual Services
backend:  ## Start only backend services (database + MQTT + API)
	@echo "🔧 Starting backend services..."
	docker-compose -f infra/docker-compose.yml up -d postgres mosquitto backend
	@echo "✅ Backend services started"
	@echo "   API: http://localhost:8000"

database:  ## Start only database service  
	@echo "🗄️  Starting database..."
	docker-compose -f infra/docker-compose.yml up -d postgres
	@echo "✅ Database started: localhost:5432"

frontend:  ## Start frontend in development mode (requires Node.js)
	@echo "🌐 Starting frontend development server..."
	@if [ ! -d "web/node_modules" ]; then \
		echo "📦 Installing frontend dependencies..."; \
		cd web && npm install; \
	fi
	cd web && npm run dev

# Development & Testing
simulate:  ## Run track simulator (default 10 minutes)
	@echo "🎯 Starting track simulator..."
	@if [ ! -f "sim/.venv/bin/python" ]; then \
		echo "📦 Setting up simulator environment..."; \
		cd sim && python -m venv .venv && .venv/bin/pip install -r requirements.txt; \
	fi
	cd sim && .venv/bin/python tracks_sim.py --duration $(or $(DURATION),10) --mqtt-host localhost
	@echo "✅ Simulation completed"

simulate-docker:  ## Run simulator in Docker (when backend is in Docker)
	@echo "🎯 Starting track simulator (Docker mode)..."
	docker run --rm --network host -v $(PWD)/sim:/app -w /app python:3.11-slim sh -c "pip install -r requirements.txt && python tracks_sim.py --duration $(or $(DURATION),10) --mqtt-host localhost"

test-api:  ## Test backend API endpoints
	@echo "🧪 Testing API endpoints..."
	@curl -s http://localhost:8000/health | python -m json.tool || echo "❌ Backend not responding"
	@echo ""
	@curl -s http://localhost:8000/map/state | python -c "import sys,json; data=json.load(sys.stdin); print(f'✅ Map state: {len(data.get(\"positions\", []))} positions, {len(data.get(\"alerts\", []))} alerts')" || echo "❌ Map state endpoint failed"
	@echo ""
	@curl -s http://localhost:8000/api/assets | python -c "import sys,json; data=json.load(sys.stdin); print(f'✅ Assets: {len(data.get(\"assets\", []))} tracked')" || echo "❌ Assets endpoint failed"

# Database Management
db-shell:  ## Open PostgreSQL shell
	@echo "🗄️  Opening database shell..."
	docker-compose -f infra/docker-compose.yml exec postgres psql -U trinetra -d trinetra

db-reset:  ## Reset database (WARNING: Deletes all data)
	@echo "⚠️  Resetting database (this will delete all data)..."
	@read -p "Are you sure? [y/N] " -n 1 -r; \
	echo ""; \
	if [[ $$REPLY =~ ^[Yy]$$ ]]; then \
		docker-compose -f infra/docker-compose.yml down -v; \
		docker-compose -f infra/docker-compose.yml up -d postgres; \
		sleep 5; \
		echo "✅ Database reset completed"; \
	else \
		echo "❌ Database reset cancelled"; \
	fi

# Maintenance
clean:  ## Clean up Docker containers and volumes
	@echo "🧹 Cleaning up Docker resources..."
	docker-compose -f infra/docker-compose.yml down -v
	docker system prune -f
	@echo "✅ Cleanup completed"

install-deps:  ## Install all dependencies locally (optional)
	@echo "📦 Installing backend dependencies..."
	cd backend && python -m venv .venv && .venv/bin/pip install -r requirements.txt
	@echo "📦 Installing simulator dependencies..."
	cd sim && python -m venv .venv && .venv/bin/pip install -r requirements.txt
	@echo "📦 Installing frontend dependencies..."
	cd web && npm install
	@echo "✅ All dependencies installed"

# Docker Management
build:  ## Build all Docker images
	@echo "🔨 Building Docker images..."
	docker-compose -f infra/docker-compose.yml build
	@echo "✅ Images built"

pull:  ## Pull latest base images
	@echo "📥 Pulling latest images..."
	docker-compose -f infra/docker-compose.yml pull
	@echo "✅ Images updated"

# Development Shortcuts
dev:  ## Quick development setup (backend + simulate)
	@echo "🚀 Quick development setup..."
	make backend
	@echo "⏳ Waiting for services to be ready..."
	@sleep 10
	make test-api
	make simulate DURATION=5
	@echo "✅ Development environment ready!"

demo:  ## Full demo setup (all services + simulation)
	@echo "🎬 Setting up full demo..."
	make up
	@echo "⏳ Waiting for all services to be ready..."
	@sleep 15
	make test-api
	@echo "🎯 Starting demonstration simulation..."
	make simulate DURATION=20
	@echo "✅ Demo completed! Check http://localhost:3000"

# Monitoring
monitor:  ## Monitor system resources
	@echo "📊 System Resource Monitor:"
	@echo "=========================="
	@docker stats --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.NetIO}}" --no-stream
	@echo ""
	@echo "Service Health:"
	@echo "==============="
	@make status

# Backup & Restore
backup:  ## Backup database data
	@echo "💾 Creating database backup..."
	docker-compose -f infra/docker-compose.yml exec -T postgres pg_dump -U trinetra trinetra > backup_$(shell date +%Y%m%d_%H%M%S).sql
	@echo "✅ Backup created"

# Production helpers (for deployment)
prod-up:  ## Start in production mode
	@echo "🏭 Starting production deployment..."
	docker-compose -f infra/docker-compose.yml -f infra/docker-compose.prod.yml up -d
	@echo "✅ Production services started"

# Validation
validate:  ## Validate system configuration
	@echo "✅ Validating system configuration..."
	@if ! command -v docker &> /dev/null; then echo "❌ Docker not installed"; exit 1; fi
	@if ! command -v docker-compose &> /dev/null; then echo "❌ Docker Compose not installed"; exit 1; fi
	@echo "✅ Docker environment OK"
	@docker-compose -f infra/docker-compose.yml config > /dev/null && echo "✅ Docker Compose config valid"
	@if [ -f "web/package.json" ]; then echo "✅ Frontend config found"; fi
	@if [ -f "backend/requirements.txt" ]; then echo "✅ Backend config found"; fi
	@if [ -f "sim/requirements.txt" ]; then echo "✅ Simulator config found"; fi
	@echo "✅ All configurations validated"

# Documentation
docs:  ## Generate/view documentation
	@echo "📚 Opening documentation..."
	@if command -v python3 &> /dev/null; then \
		python3 -m webbrowser http://localhost:8000/docs; \
	fi
	@echo "API Documentation: http://localhost:8000/docs"
	@echo "System Dashboard: http://localhost:3000"

# Quick targets for hackathon demos
hackathon:  ## Complete hackathon setup (validate + up + simulate)
	@echo "🏆 HACKATHON QUICK SETUP"
	@echo "========================"
	make validate
	make up
	@sleep 15
	make simulate DURATION=30 &
	@echo ""
	@echo "🎯 HACKATHON DEMO READY!"
	@echo "========================"
	@echo "Frontend Dashboard: http://localhost:3000"
	@echo "API Documentation: http://localhost:8000/docs"
	@echo "Simulation running for 30 minutes..."
	@echo ""
	@echo "Demo talking points:"
	@echo "- Real-time asset tracking with WebSocket updates"
	@echo "- Multi-tier geofencing (3 security zones)"
	@echo "- Behavioral anomaly detection (loitering, patrolling, speed)"
	@echo "- PostGIS geospatial database with spatial indexes"
	@echo "- MQTT pub/sub architecture for scalability"
	@echo "- React + Leaflet interactive mapping"

# Default target points to help
.DEFAULT_GOAL := help