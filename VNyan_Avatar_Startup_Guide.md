# 🎭 VNyan Avatar System Startup Guide

**Complete setup guide for launching Z-WAIF with VNyan avatar integration using startup.bat**

## 🚀 Quick Start

### 1. Prerequisites

**Required Software:**
- Python 3.8+ (with pip)
- VNyan application (latest version)
- Z-WAIF experimental build v2.2.1

**Optional but Recommended:**
- VTube Studio (for dual avatar system)
- A VTuber model loaded in VNyan

### 2. VNyan Configuration

Before running `startup.bat`, configure VNyan:

1. **Launch VNyan**
2. **Enable WebSocket Support:**
   - Go to Settings → WebSocket
   - Enable "WebSocket Server"
   - Set Port to `8000` (default)
   - Enable "Allow external connections"
   - Click "Apply" or "Save"
3. **Load Your Model:**
   - Load your VTuber model
   - Ensure model has emotion parameters configured
   - Test basic animations work

### 3. Z-WAIF Configuration

1. **Copy Environment Template:**
   ```bash
   copy avatar_env_template.txt .env
   ```

2. **Edit .env file** (optional - defaults work for most users):
   ```env
   # Core VNyan Settings
   MODULE_VNYAN=ON
   USE_VNYAN=true
   VNYAN_HOST=localhost
   VNYAN_PORT=8000
   
   # VNyan Features
   VNYAN_AUTO_EMOTION_DETECTION=true
   VNYAN_BREATHING_ENABLED=true
   VNYAN_EYE_MOVEMENT_ENABLED=true
   VNYAN_PHYSICS_EFFECTS_ENABLED=true
   ```

### 4. Launch System

**Simple Method:**
```bash
startup.bat
```

The startup script will:
- ✅ Check system requirements
- ✅ Verify avatar system files
- ✅ Initialize VNyan integration
- ✅ Start unified avatar controller
- ✅ Enable emotion detection engine
- ✅ Launch Z-WAIF main application

## 📊 System Status Check

After startup, you should see:

```
=============================================
      Z-WAIF Avatar System Launcher
=============================================

[OK] Found .env configuration file
[OK] Python installation found
[OK] VNyan integration module found
[OK] VTube Studio v2.2.1 integration module found
[OK] Unified Avatar Controller found
[OK] Avatar System Manager found

[INFO] Starting main application...

[INFO] Initializing the following systems:
  - Enhanced Logging System
  - Emotion Detection Engine  
  - VTube Studio v2.2.1 Integration
  - VNyan Advanced Integration
  - Unified Avatar Controller
  - Background Behaviors Engine
```

## 🔧 Advanced Configuration

### Environment Variables

Complete `.env` configuration options:

```env
# =============================================================================
# VNYAN INTEGRATION SETTINGS
# =============================================================================

# VNyan Core Configuration
USE_VNYAN=true
VNYAN_HOST=localhost
VNYAN_PORT=8000
USE_ADVANCED_VNYAN=true

# VNyan Performance Settings  
VNYAN_UPDATE_FPS=20
VNYAN_EMOTION_INTENSITY_DEFAULT=0.8
VNYAN_AUTO_EMOTION_DETECTION=true

# VNyan Background Behaviors
VNYAN_BREATHING_ENABLED=true
VNYAN_EYE_MOVEMENT_ENABLED=true
VNYAN_IDLE_SWAY_ENABLED=true
VNYAN_MICRO_EXPRESSIONS_ENABLED=true
VNYAN_HEAD_MOVEMENT_ENABLED=false

# VNyan Advanced Features
VNYAN_PHYSICS_EFFECTS_ENABLED=true
VNYAN_PARTICLE_EFFECTS_ENABLED=true
VNYAN_NODE_GRAPHS_ENABLED=true
VNYAN_CUSTOM_ANIMATIONS_ENABLED=true

# VNyan Connection Settings
VNYAN_CONNECTION_TIMEOUT=5.0
VNYAN_PING_INTERVAL=20
VNYAN_MAX_RECONNECT_ATTEMPTS=5
VNYAN_FALLBACK_MODE=DIRECT_CONNECTION

# VNyan Debug Settings
VNYAN_DEBUG_MODE=false
VNYAN_LOG_COMMANDS=false
VNYAN_MOCK_MODE=false

# =============================================================================
# UNIFIED AVATAR CONTROLLER SETTINGS
# =============================================================================

# Unified Controller Configuration
UNIFIED_CONTROLLER_FPS=20
EMOTION_SYNC_MODE=PARALLEL
AUTO_EMOTION_DETECTION=true
UNIFIED_BACKGROUND_BEHAVIORS=true
```

### Performance Tuning

For high-performance setups:

```env
# High Performance Mode
VNYAN_UPDATE_FPS=30
UNIFIED_CONTROLLER_FPS=30
AVATAR_THREAD_POOL_SIZE=8

# Memory Optimization
AVATAR_MEMORY_CLEANUP_INTERVAL=180
AVATAR_QUEUE_MAX_SIZE=50
```

For lower-end systems:

```env
# Performance Mode
VNYAN_UPDATE_FPS=15
UNIFIED_CONTROLLER_FPS=15
AVATAR_THREAD_POOL_SIZE=2

# Reduce Features
VNYAN_PHYSICS_EFFECTS_ENABLED=false
VNYAN_PARTICLE_EFFECTS_ENABLED=false
```

## 🧪 Testing the Integration

### 1. Basic Connection Test

After startup, check console output for:
```
[INFO] VNyan integration initialized successfully
[INFO] VNyan background behaviors configured
[INFO] VNyan auto emotion detection enabled
[INFO] Unified Avatar Controller started (VTube: true, VNyan: true)
```

### 2. Emotion Test

1. **Speak to Z-WAIF:** Use the microphone to say something emotional
2. **Watch VNyan:** Model should respond with appropriate emotion
3. **Check Console:** Look for emotion detection messages

Example console output:
```
[INFO] Auto-detected emotion from speech: happy (0.80)
[INFO] Applied VNyan emotion: happy
[INFO] Queued emotion: happy (intensity: 0.8, target: both)
```

### 3. Manual Emotion Test

In Z-WAIF console, test manual emotions:
- Say something happy → Watch for smile/joy animation
- Say something sad → Watch for sad expression
- Say something exciting → Watch for excited animation

## 🛠️ Troubleshooting

### Common Issues

**❌ VNyan Connection Failed**
```
[ERROR] VNyan connection thread error: Connection refused
```
**Solution:**
1. Ensure VNyan is running
2. Check WebSocket is enabled in VNyan settings
3. Verify port 8000 is not blocked by firewall
4. Try changing `VNYAN_PORT` in .env

**❌ Module Import Errors**
```
[ERROR] VNyan integration module missing!
```
**Solution:**
1. Install dependencies: `pip install -r requirements.txt`
2. Check all avatar system files are present
3. Verify Python environment is correctly activated

**❌ Emotions Not Working**
```
[WARNING] VNyan emotion application error
```
**Solution:**
1. Check VNyan model has emotion parameters
2. Verify auto emotion detection is enabled
3. Test manual emotions first
4. Check console for specific error messages

**❌ Performance Issues**
```
[WARNING] Avatar systems partially ready: 60% health
```
**Solution:**
1. Reduce FPS settings in .env
2. Disable physics/particle effects
3. Close other heavy applications
4. Check system resource usage

### Debug Mode

Enable detailed logging:

```env
VNYAN_DEBUG_MODE=true
VNYAN_LOG_COMMANDS=true
AVATAR_DEBUG_MODE=true
AVATAR_LOG_PERFORMANCE=true
```

### Network Issues

For remote VNyan setup:

```env
VNYAN_HOST=192.168.1.100  # Replace with actual IP
VNYAN_PORT=8000
VNYAN_CONNECTION_TIMEOUT=10.0
```

## 🎯 Feature Overview

### Automatic Emotion Detection

The system automatically detects emotions from:
- **Speech Input:** AI analyzes what you say to Z-WAIF
- **Text Patterns:** Keywords and emotional content
- **Context Analysis:** Previous conversation context

**Supported Emotions:**
- Primary: Happy, Sad, Angry, Surprised, Fearful
- Complex: Excited, Embarrassed, Playful, Confused
- Social: Love, Grateful, Proud, Envious
- States: Sleepy, Determined, Serene, Curious

### Background Behaviors

**Breathing Animation:**
- Natural chest/body movement
- Configurable rate and intensity
- Automatic synchronization

**Eye Movement:**
- Random eye tracking
- Natural blinking patterns
- Gaze direction changes

**Micro-expressions:**
- Small facial animations
- Adds liveliness to static poses
- Random frequency control

**Physics Effects:**
- Hair/clothing movement
- Interactive environment responses
- Particle system integration

### Advanced Features

**Node Graph Support:**
- Automated node execution
- Custom animation triggers
- Complex behavior chains

**Unified Controller:**
- Manages both VNyan and VTube Studio
- Synchronized emotion application
- Parallel or sequential processing modes

**Performance Monitoring:**
- Real-time FPS tracking
- Memory usage optimization
- Error recovery systems

## 🔗 Integration with Other Systems

### VTube Studio Dual Setup

Enable both systems:

```env
MODULE_VTUBE=ON
MODULE_VNYAN=ON
EMOTION_SYNC_MODE=PARALLEL
```

### Discord/Twitch Integration

Enable external platform support:

```env
MODULE_DISCORD=ON
TWITCH_ENABLED=true
```

### Custom Model Support

For specific VTuber models:

```env
# Adjust emotion intensity for your model
VNYAN_EMOTION_INTENSITY_DEFAULT=1.2
VNYAN_BREATHING_RATE=0.3
VNYAN_EYE_MOVEMENT_FREQUENCY=1.5
```

## 📞 Support

**Common Solutions:**
1. Restart VNyan and Z-WAIF if connection issues occur
2. Check firewall settings for port 8000
3. Update VNyan to latest version
4. Verify model compatibility with emotion parameters
5. Test with default settings first before customizing

**Log Files:**
- System logs: `utils/logs/`
- Performance logs: `performance.log`
- Debug logs: `LiveLog.json`

**Quick Restart:**
If issues occur, try this sequence:
1. Close Z-WAIF
2. Close VNyan
3. Restart VNyan and enable WebSocket
4. Run `startup.bat` again

---

**🎭 Your VNyan avatar should now respond naturally to your conversations with Z-WAIF! The system will automatically detect emotions from your speech and apply appropriate animations to your VTuber model.** 