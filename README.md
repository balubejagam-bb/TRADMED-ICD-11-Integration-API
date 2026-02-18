# TRADMED-ICD-11 Integration API

A comprehensive AI-enhanced system that bridges Traditional Medicine (TRADMED) taxonomy with ICD-11 classifications using FHIR standards and AI-assisted ontology mapping.

## 🏥 Features

### Core Functionalities
- **AI-Powered Medical Chatbot**: Intelligent conversational interface with Gemini API integration
- **Medical Document Analysis Hub**: Comprehensive document processing and analysis
- **Personalized User Dashboards**: Individualized portals with mapping history and progress tracking
- **Adaptive Learning Chatbots**: AI chatbots that adapt to user roles and preferences
- **Real-Time Notification System**: Comprehensive alert system for all users
- **Centralized Admin Dashboard**: Master control panel for system management
- **Advanced Analytics**: Deep learning integration for pattern recognition
- **Ontology Mapping Engine**: AI and NLP models for semantic alignment
- **FHIR-Compliant Data Exchange**: RESTful APIs conforming to HL7-FHIR standards
- **3D Visualization**: Interactive 3D mapping visualizations using Plotly.js

### User Roles
- **Patient**: Access to symptom analysis and treatment recommendations
- **Doctor**: Advanced mapping tools and clinical decision support
- **Researcher**: Research tools and data analysis capabilities
- **Admin**: System administration and user management

## 🚀 Quick Start

### Prerequisites
- Python 3.8 or higher
- pip (Python package installer)
- Git

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd tradmed_icd11_api
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables**
   ```bash
   cp config.env .env
   ```
   
   Edit `.env` file and add your Gemini API key:
   ```
   GEMINI_API_KEY=your-gemini-api-key-here
   SECRET_KEY=your-secret-key-here
   ```

4. **Initialize the database**
   ```bash
   python init_db.py
   ```

5. **Run the application**
   ```bash
   python app.py
   ```

6. **Access the application**
   Open your browser and go to `http://localhost:5000`

### Demo Credentials
- **Admin**: `admin` / `admin123`
- **Doctor**: `doctor1` / `doctor123`
- **Researcher**: `researcher1` / `researcher123`
- **Patient**: `patient1` / `patient123`

## 📁 Project Structure

```
tradmed_icd11_api/
├── app/
│   ├── models/           # Database models
│   ├── routes/           # Flask routes and blueprints
│   ├── utils/            # Utility functions (Gemini API, Mapping Engine)
│   ├── static/          # Static files (CSS, JS, images)
│   └── templates/       # HTML templates
├── config/              # Configuration files
├── database/            # Database files
├── static/              # Global static files
├── templates/           # Global templates
├── app.py              # Main Flask application
├── init_db.py          # Database initialization script
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

## 🔧 Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Flask secret key | `dev-secret-key-change-in-production` |
| `DATABASE_URL` | Database connection string | `sqlite:///tradmed_icd11.db` |
| `GEMINI_API_KEY` | Google Gemini API key | Required |
| `MAIL_SERVER` | SMTP server for emails | Optional |
| `MAIL_PORT` | SMTP port | `587` |
| `MAIL_USE_TLS` | Use TLS for email | `True` |
| `MAIL_USERNAME` | Email username | Optional |
| `MAIL_PASSWORD` | Email password | Optional |

### Gemini API Setup

1. Go to [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Create a new API key
3. Add the key to your `.env` file:
   ```
   GEMINI_API_KEY=your-api-key-here
   ```

## 🎯 Usage

### For Patients
1. **Login** with patient credentials
2. **Describe symptoms** in the AI chat interface
3. **Get recommendations** for both traditional and modern treatments
4. **View mapping results** in 3D visualization
5. **Track progress** in your personal dashboard

### For Doctors
1. **Login** with doctor credentials
2. **Create mappings** between TRADMED and ICD-11 terms
3. **Use AI suggestions** for mapping assistance
4. **Verify mappings** created by other users
5. **Access analytics** for clinical insights

### For Researchers
1. **Login** with researcher credentials
2. **Analyze patterns** in mapping data
3. **Export data** for research purposes
4. **Collaborate** with other researchers
5. **Access advanced tools** for data analysis

### For Administrators
1. **Login** with admin credentials
2. **Manage users** and their roles
3. **Monitor system** performance and usage
4. **Send notifications** to users
5. **Configure system** settings

## 🔍 API Endpoints

### Authentication
- `POST /auth/login` - User login
- `POST /auth/register` - User registration
- `GET /auth/logout` - User logout

### Dashboard
- `GET /dashboard/` - Main dashboard
- `GET /dashboard/profile` - User profile
- `GET /dashboard/notifications` - User notifications
- `GET /dashboard/analytics` - User analytics

### Mapping
- `GET /mapping/` - Mapping interface
- `POST /mapping/create` - Create new mapping
- `POST /mapping/ai-suggest` - Get AI suggestions
- `GET /mapping/visualize/<id>` - Visualize mapping

### API
- `POST /api/chat/send` - Send chat message
- `GET /api/chat/sessions` - Get chat sessions
- `POST /api/mapping/suggest` - Suggest mappings
- `GET /api/notifications/unread-count` - Get unread count

### Admin
- `GET /admin/` - Admin dashboard
- `GET /admin/users` - User management
- `GET /admin/mappings` - Mapping management
- `POST /admin/notifications/send` - Send notifications

## 🎨 Features in Detail

### AI-Powered Chatbot
- **Context-aware responses** based on user role
- **Medical terminology** understanding
- **Symptom analysis** with both traditional and modern perspectives
- **Treatment recommendations** with confidence scores
- **Learning from interactions** to improve responses

### Mapping Engine
- **Bidirectional mapping** between TRADMED and ICD-11
- **Confidence scoring** for mapping accuracy
- **AI-assisted suggestions** using Gemini API
- **Validation tools** for mapping verification
- **Batch processing** capabilities

### 3D Visualization
- **Interactive 3D plots** using Plotly.js
- **Mapping relationships** visualization
- **Confidence score** representation
- **Real-time updates** for new mappings
- **Export capabilities** for presentations

### Real-Time Notifications
- **WebSocket integration** for instant updates
- **Priority-based alerts** (low, normal, high, urgent)
- **Multi-channel delivery** (in-app, email)
- **User-specific notifications** based on role
- **Interactive notification** actions

## 🛠️ Development

### Running in Development Mode
```bash
export FLASK_ENV=development
export FLASK_DEBUG=True
python app.py
```

### Database Migrations
```bash
# Create new migration
flask db migrate -m "Description of changes"

# Apply migrations
flask db upgrade
```

### Testing
```bash
# Run tests (when implemented)
python -m pytest tests/
```

## 📊 Sample Data

The system comes with sample data including:

### TRADMED Terms
- **Jwara** (Ayurveda) - Fever
- **Kasa** (Ayurveda) - Cough
- **Suyam** (Siddha) - Diabetes
- **Humma** (Unani) - Fever
- **Pranayama** (Yoga) - Breathing exercises

### ICD-11 Terms
- **MG30** - Fever, unspecified
- **CA40** - Cough
- **5A10** - Type 2 diabetes mellitus
- **MG30.0** - Hyperthermia
- **QC00** - Breathing exercises

### Sample Mappings
- Jwara → MG30 (Fever)
- Kasa → CA40 (Cough)
- Suyam → 5A10 (Type 2 diabetes)

## 🔒 Security

- **Password hashing** using Werkzeug
- **Session management** with Flask-Login
- **CSRF protection** with Flask-WTF
- **Role-based access control**
- **Input validation** and sanitization
- **SQL injection prevention** with SQLAlchemy ORM

## 🚀 Deployment

### Production Setup
1. **Set production environment variables**
2. **Use a production WSGI server** (e.g., Gunicorn)
3. **Set up a reverse proxy** (e.g., Nginx)
4. **Configure SSL/TLS** certificates
5. **Set up monitoring** and logging

### Docker Deployment (Optional)
```bash
# Build Docker image
docker build -t tradmed-icd11-api .

# Run container
docker run -p 5000:5000 tradmed-icd11-api
```

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📄 License

This project is developed for the SAMARTHA 2025 Hackathon.

## 🆘 Support

For support and questions:
- Create an issue in the repository
- Contact the development team
- Check the documentation

## 🔮 Future Enhancements

- **Mobile app** development
- **Advanced AI models** integration
- **Multi-language support**
- **Blockchain integration** for data integrity
- **IoT device integration**
- **Advanced analytics** with machine learning
- **API rate limiting** and caching
- **Automated testing** suite
- **Performance optimization**
- **Scalability improvements**

---

**Built with ❤️ for SAMARTHA 2025 Hackathon**
