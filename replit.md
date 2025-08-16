# Overview

This is "اكسيرا" (Axera), an Arabic educational AI platform built with Flask that helps Egyptian students with their studies. The application allows students to ask questions either by typing text or uploading images, and uses Google's Gemini AI to provide contextual answers based on the Egyptian curriculum. Students can upload PDF curriculum materials to improve answer accuracy, engage in chat conversations with the AI, and manage their questions through a coin-based system.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Frontend Architecture
- **Template Engine**: Jinja2 templates with Arabic RTL support
- **UI Framework**: Bootstrap 5 with custom dark theme CSS
- **Language Support**: Full Arabic interface with proper RTL text direction
- **Responsive Design**: Mobile-first approach with adaptive layouts
- **Client-side Logic**: Vanilla JavaScript for form validation, file uploads, and chat functionality

## Backend Architecture
- **Web Framework**: Flask with SQLAlchemy ORM
- **Database Models**: User management, questions, chat sessions, and curriculum storage
- **Authentication**: Session-based with password hashing using Werkzeug
- **File Management**: Secure file upload handling with UUID-based naming
- **Error Handling**: Comprehensive logging and user-friendly error messages

## Data Storage Solutions
- **Primary Database**: SQLAlchemy with configurable database URL (supports PostgreSQL)
- **File Storage**: Local file system for uploaded images and PDFs
- **Session Management**: Flask sessions with configurable secret key
- **Data Models**: User profiles, question history, chat sessions, and curriculum content

## Authentication and Authorization
- **User Registration**: Username/email uniqueness validation with academic year selection
- **Password Security**: Werkzeug password hashing and verification
- **Session Management**: Flask session-based authentication
- **Access Control**: Coin-based system for premium features (image questions cost 1 coin)

## Core Features
- **Question Types**: Text-based (free) and image-based (1 coin) question submission
- **Multi-Question Support**: Automatic detection and solving of multiple questions in a single image
- **AI Integration**: Google Gemini 2.5 Flash model for question analysis and responses
- **Smart Response System**: Brief answers for general subjects, detailed step-by-step solutions for math/physics/chemistry
- **Curriculum Context**: PDF upload and text extraction for improved answer accuracy
- **Chat System**: Follow-up conversations on answered questions with support for multiple question requests
- **User Dashboard**: Question history, statistics, and account management
- **Markdown Support**: Rich text formatting for better answer presentation

# External Dependencies

## AI Services
- **Google Gemini API**: Primary AI service for question analysis and chat responses
- **Model**: Gemini 2.5 Flash for image understanding and text generation
- **Authentication**: API key-based authentication via environment variables

## Third-party Libraries
- **Flask Ecosystem**: Flask, Flask-SQLAlchemy for web framework and ORM
- **Image Processing**: Pillow (PIL) for image optimization and format conversion
- **Security**: Werkzeug for password hashing and secure filename handling
- **Frontend**: Bootstrap 5, Font Awesome icons, Google Fonts (Cairo, Tajawal)

## Configuration Requirements
- **Environment Variables**: DATABASE_URL, GEMINI_API_KEY, SESSION_SECRET
- **File Upload Limits**: 16MB maximum file size with support for images and PDFs
- **Database**: Configurable database connection with connection pooling