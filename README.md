# FIZI Fitness Trainer

A full-stack AI-powered fitness training application with machine learning integration.

## 🏗️ Project Structure

```
FIZI/
├── frontend/          # React + Vite frontend
├── backend/           # FastAPI backend
├── ml/               # Machine learning models and utilities
└── .venv/            # Python virtual environment
```

## 🚀 Tech Stack

### Frontend
- **React** with **Vite** - Fast, modern frontend framework
- **Tailwind CSS** - Utility-first CSS framework
- **daisyUI** - Component library for Tailwind CSS
- **ESLint + Prettier** - Code quality and formatting

### Backend
- **FastAPI** - High-performance Python web framework
- **Uvicorn** - ASGI server
- **Pydantic** - Data validation
- **CORS** - Cross-origin resource sharing enabled

### ML (Future Integration)
- Models directory for trained models
- Data directory for datasets
- Notebooks for experimentation
- Utils for preprocessing and inference

## 📦 Installation

### Prerequisites
- Node.js (v18 or higher)
- Python (v3.9 or higher)

### Frontend Setup

```bash
cd frontend
npm install
npm run dev
```

The frontend will run at `http://localhost:5173` (or another available port).

### Backend Setup

1. Activate the virtual environment:
```bash
# Windows
.venv\Scripts\activate

# macOS/Linux
source .venv/bin/activate
```

2. Install dependencies:
```bash
cd backend
pip install -r requirements.txt
```

3. Run the server:
```bash
python main.py
```

The backend API will run at `http://localhost:8000`.

## 🔧 Development

### Frontend Commands
- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm run lint` - Run ESLint
- `npm run preview` - Preview production build

### Backend Commands
- `python main.py` - Start FastAPI server with auto-reload
- Access API docs at `http://localhost:8000/docs`

## 📁 Detailed Structure

### Frontend (`/frontend`)
```
frontend/
├── src/
│   ├── components/    # Reusable React components
│   ├── pages/         # Page components
│   ├── hooks/         # Custom React hooks
│   ├── utils/         # Utility functions
│   ├── App.jsx        # Main App component
│   └── index.css      # Tailwind CSS imports
├── public/            # Static assets
└── package.json       # Node dependencies
```

### Backend (`/backend`)
```
backend/
├── app/
│   ├── routers/       # API route handlers
│   ├── models/        # Pydantic models
│   └── services/      # Business logic
├── main.py            # FastAPI application entry point
└── requirements.txt   # Python dependencies
```

### ML (`/ml`)
```
ml/
├── models/            # Trained ML models
├── data/              # Training datasets
├── notebooks/         # Jupyter notebooks
├── utils/             # ML utility functions
└── requirements.txt   # ML dependencies (for future use)
```

## 🎯 Features

- ✅ Modern React frontend with Tailwind CSS and daisyUI
- ✅ FastAPI backend with CORS enabled
- ✅ Python virtual environment configured
- ✅ ESLint and Prettier for code quality
- ✅ Scalable project structure
- ✅ Ready for ML model integration

## 🔮 Future Enhancements

- Integrate machine learning models for personalized workout recommendations
- User authentication and profile management
- Workout tracking and progress visualization
- Real-time exercise form correction using computer vision
- Nutrition tracking and meal planning

## 📝 API Endpoints

### Health Check
- `GET /` - Root health check
- `GET /api/health` - API health status

### Workout (Demo)
- `POST /api/workout/generate` - Generate personalized workout plan

API documentation is available at `http://localhost:8000/docs` when the server is running.

## 🤝 Contributing

1. Create a feature branch
2. Make your changes
3. Run linting and formatting
4. Submit a pull request

## 📄 License

This project is licensed under the MIT License.

---

Built with ❤️ for fitness enthusiasts
