"""
Real-time Avatar System Dashboard for Z-WAIF
Provides web-based monitoring and control interface for VTube Studio, VNyan, 
and Unified Avatar Controller with live metrics, emotion tracking, and system status.
"""

import os
import json
import time
import asyncio
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
import threading
from collections import deque, defaultdict

# Dashboard framework imports
try:
    import dash
    from dash import dcc, html, Input, Output, State, callback_context
    import plotly.graph_objs as go
    import plotly.express as px
    from flask import Flask, request
    DASH_AVAILABLE = True
except ImportError:
    DASH_AVAILABLE = False

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    PANDAS_AVAILABLE = False

from .enhanced_logging import avatar_logger, LogLevel, LogCategory
from .avatar_config_manager import get_config, global_config_manager
from .emotion_detection_engine import emotion_engine, EmotionType

class AvatarDashboard:
    """Real-time dashboard for avatar system monitoring"""
    
    def __init__(self, host: str = "localhost", port: int = 8050):
        self.host = host
        self.port = port
        self.app = None
        self.server = None
        
        # Data storage
        self.metrics_history = deque(maxlen=1000)
        self.emotion_history = deque(maxlen=500)
        self.system_logs = deque(maxlen=200)
        self.connection_status = {}
        
        # Update intervals
        self.update_interval = 1000  # 1 second
        self.running = False
        
        # Thread for data collection
        self.data_thread = None
        self._lock = threading.Lock()
        
        if not DASH_AVAILABLE:
            avatar_logger.system(LogLevel.WARNING, "Dash not available, dashboard disabled")
            return
        
        self.setup_dashboard()
        avatar_logger.system(LogLevel.INFO, f"Avatar Dashboard initialized on {host}:{port}")
    
    def setup_dashboard(self):
        """Setup the Dash application"""
        if not DASH_AVAILABLE:
            return
        
        self.app = dash.Dash(__name__, title="Z-WAIF Avatar Dashboard")
        self.server = self.app.server
        
        # Define the layout
        self.app.layout = html.Div([
            dcc.Interval(
                id='interval-component',
                interval=self.update_interval,
                n_intervals=0
            ),
            
            # Header
            html.Div([
                html.H1("Z-WAIF Avatar System Dashboard", 
                       style={'textAlign': 'center', 'color': '#2c3e50', 'marginBottom': 30}),
                html.Hr()
            ]),
            
            # System Status Row
            html.Div([
                html.Div([
                    html.H3("System Status", style={'color': '#34495e'}),
                    html.Div(id="system-status-cards")
                ], className="six columns"),
                
                html.Div([
                    html.H3("Performance Metrics", style={'color': '#34495e'}),
                    dcc.Graph(id="performance-graph")
                ], className="six columns")
            ], className="row"),
            
            html.Hr(),
            
            # Emotion Tracking Row
            html.Div([
                html.Div([
                    html.H3("Current Emotion", style={'color': '#34495e'}),
                    html.Div(id="current-emotion-display")
                ], className="six columns"),
                
                html.Div([
                    html.H3("Emotion History", style={'color': '#34495e'}),
                    dcc.Graph(id="emotion-history-graph")
                ], className="six columns")
            ], className="row"),
            
            html.Hr(),
            
            # Configuration and Controls Row
            html.Div([
                html.Div([
                    html.H3("System Configuration", style={'color': '#34495e'}),
                    html.Div(id="config-controls")
                ], className="six columns"),
                
                html.Div([
                    html.H3("System Logs", style={'color': '#34495e'}),
                    html.Div(id="system-logs-display")
                ], className="six columns")
            ], className="row"),
            
            html.Hr(),
            
            # Avatar Control Row
            html.Div([
                html.Div([
                    html.H3("Avatar Controls", style={'color': '#34495e'}),
                    html.Div(id="avatar-controls")
                ], className="twelve columns")
            ], className="row")
            
        ], style={'margin': '20px'})
        
        # Setup callbacks
        self.setup_callbacks()
    
    def setup_callbacks(self):
        """Setup Dash callbacks for interactive updates"""
        if not self.app:
            return
        
        @self.app.callback(
            [Output('system-status-cards', 'children'),
             Output('performance-graph', 'figure'),
             Output('current-emotion-display', 'children'),
             Output('emotion-history-graph', 'figure'),
             Output('config-controls', 'children'),
             Output('system-logs-display', 'children'),
             Output('avatar-controls', 'children')],
            [Input('interval-component', 'n_intervals')]
        )
        def update_dashboard(n):
            """Update all dashboard components"""
            try:
                status_cards = self.create_status_cards()
                performance_fig = self.create_performance_graph()
                emotion_display = self.create_emotion_display()
                emotion_fig = self.create_emotion_history_graph()
                config_controls = self.create_config_controls()
                logs_display = self.create_logs_display()
                avatar_controls = self.create_avatar_controls()
                
                return (status_cards, performance_fig, emotion_display, 
                       emotion_fig, config_controls, logs_display, avatar_controls)
                
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"Dashboard update error: {e}")
                empty_fig = go.Figure()
                return [html.Div("Error loading data")] * 7
    
    def create_status_cards(self) -> List[html.Div]:
        """Create system status cards"""
        config = get_config()
        
        # VTube Studio status
        vtube_status = self.get_vtube_status()
        vtube_color = "#27ae60" if vtube_status.get('connected', False) else "#e74c3c"
        
        # VNyan status
        vnyan_status = self.get_vnyan_status()
        vnyan_color = "#27ae60" if vnyan_status.get('connected', False) else "#e74c3c"
        
        # Unified Controller status
        unified_status = self.get_unified_status()
        unified_color = "#27ae60" if unified_status.get('active', False) else "#e74c3c"
        
        cards = [
            # VTube Studio Card
            html.Div([
                html.H4("VTube Studio", style={'color': '#fff', 'margin': 0}),
                html.P(f"Status: {'Connected' if vtube_status.get('connected', False) else 'Disconnected'}", 
                       style={'color': '#fff', 'margin': 0}),
                html.P(f"FPS: {vtube_status.get('fps', 0)}", style={'color': '#fff', 'margin': 0}),
                html.P(f"Model: {vtube_status.get('model', 'N/A')}", style={'color': '#fff', 'margin': 0})
            ], style={
                'backgroundColor': vtube_color,
                'padding': '15px',
                'margin': '5px',
                'borderRadius': '10px',
                'textAlign': 'center'
            }),
            
            # VNyan Card
            html.Div([
                html.H4("VNyan", style={'color': '#fff', 'margin': 0}),
                html.P(f"Status: {'Connected' if vnyan_status.get('connected', False) else 'Disconnected'}", 
                       style={'color': '#fff', 'margin': 0}),
                html.P(f"FPS: {vnyan_status.get('fps', 0)}", style={'color': '#fff', 'margin': 0}),
                html.P(f"Node Graphs: {vnyan_status.get('node_graphs', 0)}", style={'color': '#fff', 'margin': 0})
            ], style={
                'backgroundColor': vnyan_color,
                'padding': '15px',
                'margin': '5px',
                'borderRadius': '10px',
                'textAlign': 'center'
            }),
            
            # Unified Controller Card
            html.Div([
                html.H4("Unified Controller", style={'color': '#fff', 'margin': 0}),
                html.P(f"Status: {'Active' if unified_status.get('active', False) else 'Inactive'}", 
                       style={'color': '#fff', 'margin': 0}),
                html.P(f"Emotions Processed: {unified_status.get('emotions_processed', 0)}", 
                       style={'color': '#fff', 'margin': 0}),
                html.P(f"Queue Size: {unified_status.get('queue_size', 0)}", 
                       style={'color': '#fff', 'margin': 0})
            ], style={
                'backgroundColor': unified_color,
                'padding': '15px',
                'margin': '5px',
                'borderRadius': '10px',
                'textAlign': 'center'
            })
        ]
        
        return cards
    
    def create_performance_graph(self) -> go.Figure:
        """Create performance metrics graph"""
        if not self.metrics_history:
            return go.Figure().add_annotation(text="No performance data available", 
                                            xref="paper", yref="paper", x=0.5, y=0.5)
        
        with self._lock:
            metrics = list(self.metrics_history)
        
        if not PANDAS_AVAILABLE:
            # Simple plotly without pandas
            timestamps = [m['timestamp'] for m in metrics]
            cpu_usage = [m.get('cpu_usage', 0) for m in metrics]
            memory_usage = [m.get('memory_usage', 0) for m in metrics]
            
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=timestamps, y=cpu_usage, name='CPU Usage (%)', line=dict(color='#3498db')))
            fig.add_trace(go.Scatter(x=timestamps, y=memory_usage, name='Memory Usage (%)', line=dict(color='#e74c3c')))
        else:
            # Use pandas for easier data manipulation
            df = pd.DataFrame(metrics)
            fig = go.Figure()
            if 'cpu_usage' in df.columns:
                fig.add_trace(go.Scatter(x=df['timestamp'], y=df['cpu_usage'], 
                                       name='CPU Usage (%)', line=dict(color='#3498db')))
            if 'memory_usage' in df.columns:
                fig.add_trace(go.Scatter(x=df['timestamp'], y=df['memory_usage'], 
                                       name='Memory Usage (%)', line=dict(color='#e74c3c')))
        
        fig.update_layout(
            title="System Performance",
            xaxis_title="Time",
            yaxis_title="Usage (%)",
            height=300,
            margin=dict(l=50, r=50, t=50, b=50)
        )
        
        return fig
    
    def create_emotion_display(self) -> html.Div:
        """Create current emotion display"""
        current_emotion = emotion_engine.get_smoothed_emotion()
        
        if not current_emotion:
            return html.Div([
                html.H2("No emotion detected", style={'color': '#7f8c8d', 'textAlign': 'center'}),
                html.P("Waiting for input...", style={'textAlign': 'center'})
            ])
        
        # Color mapping for emotions
        emotion_colors = {
            EmotionType.HAPPY: "#f39c12",
            EmotionType.SAD: "#3498db",
            EmotionType.ANGRY: "#e74c3c",
            EmotionType.SURPRISED: "#9b59b6",
            EmotionType.FEARFUL: "#34495e",
            EmotionType.EXCITED: "#e67e22",
            EmotionType.LOVE: "#e91e63",
            EmotionType.NEUTRAL: "#95a5a6"
        }
        
        color = emotion_colors.get(current_emotion.emotion, "#95a5a6")
        
        return html.Div([
            html.H2(current_emotion.emotion.value.title(), 
                   style={'color': color, 'textAlign': 'center', 'fontSize': '3em'}),
            html.P(f"Confidence: {current_emotion.confidence:.1%}", 
                   style={'textAlign': 'center', 'fontSize': '1.2em'}),
            html.P(f"Intensity: {current_emotion.intensity:.1%}", 
                   style={'textAlign': 'center', 'fontSize': '1.2em'}),
            html.P(f"Modality: {current_emotion.modality.value.title()}", 
                   style={'textAlign': 'center'})
        ], style={'padding': '20px', 'border': f'3px solid {color}', 'borderRadius': '15px'})
    
    def create_emotion_history_graph(self) -> go.Figure:
        """Create emotion history timeline"""
        if not self.emotion_history:
            return go.Figure().add_annotation(text="No emotion data available", 
                                            xref="paper", yref="paper", x=0.5, y=0.5)
        
        with self._lock:
            emotions = list(self.emotion_history)
        
        # Create timeline data
        timestamps = [e['timestamp'] for e in emotions]
        emotion_names = [e['emotion'] for e in emotions]
        confidences = [e['confidence'] for e in emotions]
        
        # Map emotions to numeric values for plotting
        emotion_mapping = {emotion.value: i for i, emotion in enumerate(EmotionType)}
        emotion_values = [emotion_mapping.get(name, 0) for name in emotion_names]
        
        fig = go.Figure()
        
        # Create scatter plot with confidence as size
        fig.add_trace(go.Scatter(
            x=timestamps,
            y=emotion_values,
            mode='markers+lines',
            marker=dict(
                size=[c * 20 for c in confidences],
                color=emotion_values,
                colorscale='Viridis',
                showscale=True,
                colorbar=dict(title="Emotion Type")
            ),
            text=[f"{name} ({conf:.1%})" for name, conf in zip(emotion_names, confidences)],
            hovertemplate='%{text}<br>Time: %{x}<extra></extra>'
        ))
        
        fig.update_layout(
            title="Emotion Timeline",
            xaxis_title="Time",
            yaxis=dict(
                title="Emotion",
                tickmode='array',
                tickvals=list(range(len(EmotionType))),
                ticktext=[e.value.title() for e in EmotionType]
            ),
            height=300,
            margin=dict(l=50, r=50, t=50, b=50)
        )
        
        return fig
    
    def create_config_controls(self) -> html.Div:
        """Create configuration controls"""
        config = get_config()
        
        controls = [
            html.H5("Quick Settings"),
            
            # VTube FPS Control
            html.Div([
                html.Label("VTube FPS:"),
                dcc.Slider(
                    id="vtube-fps-slider",
                    min=1, max=60, step=1,
                    value=config.vtube.update_fps,
                    marks={i: str(i) for i in range(1, 61, 10)},
                    tooltip={"placement": "bottom", "always_visible": True}
                )
            ], style={'margin': '10px 0'}),
            
            # VNyan FPS Control
            html.Div([
                html.Label("VNyan FPS:"),
                dcc.Slider(
                    id="vnyan-fps-slider",
                    min=1, max=60, step=1,
                    value=config.vnyan.update_fps,
                    marks={i: str(i) for i in range(1, 61, 10)},
                    tooltip={"placement": "bottom", "always_visible": True}
                )
            ], style={'margin': '10px 0'}),
            
            # Emotion Detection Toggle
            html.Div([
                html.Label("Auto Emotion Detection:"),
                dcc.RadioItems(
                    id="emotion-detection-toggle",
                    options=[
                        {'label': 'Enabled', 'value': True},
                        {'label': 'Disabled', 'value': False}
                    ],
                    value=config.emotion_detection_enabled,
                    inline=True
                )
            ], style={'margin': '10px 0'})
        ]
        
        return html.Div(controls)
    
    def create_logs_display(self) -> html.Div:
        """Create system logs display"""
        if not self.system_logs:
            return html.Div("No recent logs", style={'color': '#7f8c8d'})
        
        with self._lock:
            logs = list(self.system_logs)
        
        log_items = []
        for log in logs[-10:]:  # Show last 10 logs
            color = {
                'INFO': '#2ecc71',
                'WARNING': '#f39c12',
                'ERROR': '#e74c3c',
                'DEBUG': '#95a5a6'
            }.get(log.get('level', 'INFO'), '#95a5a6')
            
            log_items.append(
                html.Div([
                    html.Span(f"[{log.get('timestamp', '')}] ", 
                             style={'color': '#7f8c8d', 'fontSize': '0.8em'}),
                    html.Span(f"{log.get('level', 'INFO')}: ", 
                             style={'color': color, 'fontWeight': 'bold'}),
                    html.Span(log.get('message', ''))
                ], style={'margin': '2px 0', 'fontSize': '0.9em'})
            )
        
        return html.Div(log_items, style={'maxHeight': '200px', 'overflowY': 'scroll'})
    
    def create_avatar_controls(self) -> html.Div:
        """Create avatar control buttons"""
        controls = [
            html.Div([
                html.Button("Test Happy", id="test-happy-btn", className="button", 
                           style={'margin': '5px', 'backgroundColor': '#f39c12', 'color': 'white'}),
                html.Button("Test Sad", id="test-sad-btn", className="button",
                           style={'margin': '5px', 'backgroundColor': '#3498db', 'color': 'white'}),
                html.Button("Test Angry", id="test-angry-btn", className="button",
                           style={'margin': '5px', 'backgroundColor': '#e74c3c', 'color': 'white'}),
                html.Button("Test Surprised", id="test-surprised-btn", className="button",
                           style={'margin': '5px', 'backgroundColor': '#9b59b6', 'color': 'white'}),
            ]),
            
            html.Hr(),
            
            html.Div([
                html.Button("Reset to Neutral", id="reset-neutral-btn", className="button",
                           style={'margin': '5px', 'backgroundColor': '#95a5a6', 'color': 'white'}),
                html.Button("Clear History", id="clear-history-btn", className="button",
                           style={'margin': '5px', 'backgroundColor': '#34495e', 'color': 'white'}),
                html.Button("Restart Systems", id="restart-systems-btn", className="button",
                           style={'margin': '5px', 'backgroundColor': '#e67e22', 'color': 'white'}),
            ])
        ]
        
        return html.Div(controls)
    
    def get_vtube_status(self) -> Dict[str, Any]:
        """Get VTube Studio status"""
        # This would interface with the actual VTube controller
        return {
            'connected': True,  # Placeholder
            'fps': 20,
            'model': 'Default Model'
        }
    
    def get_vnyan_status(self) -> Dict[str, Any]:
        """Get VNyan status"""
        # This would interface with the actual VNyan controller
        return {
            'connected': True,  # Placeholder
            'fps': 20,
            'node_graphs': 3
        }
    
    def get_unified_status(self) -> Dict[str, Any]:
        """Get Unified Controller status"""
        # This would interface with the actual unified controller
        return {
            'active': True,  # Placeholder
            'emotions_processed': 142,
            'queue_size': 0
        }
    
    def start_data_collection(self):
        """Start background data collection"""
        if self.running:
            return
        
        self.running = True
        self.data_thread = threading.Thread(target=self._collect_data_loop, daemon=True)
        self.data_thread.start()
        
        avatar_logger.system(LogLevel.INFO, "Dashboard data collection started")
    
    def _collect_data_loop(self):
        """Background loop for collecting system data"""
        import psutil
        
        while self.running:
            try:
                # Collect performance metrics
                current_time = datetime.now()
                
                metrics = {
                    'timestamp': current_time,
                    'cpu_usage': psutil.cpu_percent(),
                    'memory_usage': psutil.virtual_memory().percent,
                    'disk_usage': psutil.disk_usage('/').percent if os.name != 'nt' else psutil.disk_usage('C:\\').percent
                }
                
                with self._lock:
                    self.metrics_history.append(metrics)
                
                # Collect emotion data
                current_emotion = emotion_engine.get_smoothed_emotion()
                if current_emotion:
                    emotion_data = {
                        'timestamp': current_time,
                        'emotion': current_emotion.emotion.value,
                        'confidence': current_emotion.confidence,
                        'intensity': current_emotion.intensity,
                        'modality': current_emotion.modality.value
                    }
                    
                    with self._lock:
                        self.emotion_history.append(emotion_data)
                
                time.sleep(1)  # Update every second
                
            except Exception as e:
                avatar_logger.system(LogLevel.ERROR, f"Data collection error: {e}")
                time.sleep(5)  # Wait longer on error
    
    def stop_data_collection(self):
        """Stop background data collection"""
        self.running = False
        if self.data_thread:
            self.data_thread.join(timeout=2)
        
        avatar_logger.system(LogLevel.INFO, "Dashboard data collection stopped")
    
    def run(self, debug: bool = False):
        """Run the dashboard server"""
        if not DASH_AVAILABLE:
            avatar_logger.system(LogLevel.ERROR, "Cannot run dashboard: Dash not available")
            return
        
        if not self.app:
            avatar_logger.system(LogLevel.ERROR, "Dashboard not properly initialized")
            return
        
        self.start_data_collection()
        
        try:
            avatar_logger.system(LogLevel.INFO, f"Starting dashboard on http://{self.host}:{self.port}")
            self.app.run_server(host=self.host, port=self.port, debug=debug)
        except Exception as e:
            avatar_logger.system(LogLevel.ERROR, f"Dashboard server error: {e}")
        finally:
            self.stop_data_collection()

# Global dashboard instance
dashboard = None

def create_dashboard(host: str = "localhost", port: int = 8050) -> Optional[AvatarDashboard]:
    """Create and return dashboard instance"""
    global dashboard
    
    if not DASH_AVAILABLE:
        avatar_logger.system(LogLevel.WARNING, "Dashboard creation failed: Dash not available")
        return None
    
    dashboard = AvatarDashboard(host, port)
    return dashboard

def run_dashboard(host: str = "localhost", port: int = 8050, debug: bool = False):
    """Run the avatar dashboard"""
    global dashboard
    
    if not dashboard:
        dashboard = create_dashboard(host, port)
    
    if dashboard:
        dashboard.run(debug)
    else:
        avatar_logger.system(LogLevel.ERROR, "Failed to create dashboard")

# Export main components
__all__ = [
    'AvatarDashboard', 'create_dashboard', 'run_dashboard', 'dashboard'
] 