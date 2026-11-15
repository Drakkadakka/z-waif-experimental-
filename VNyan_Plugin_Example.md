# 🎭 VNyan Plugin Example for Z-Waif Integration

This document provides step-by-step instructions for setting up VNyan node graphs to work with Z-Waif's advanced VNyan integration system.

## 🚀 Quick Setup Guide

### 1. Enable VNyan WebSocket Server

1. Open VNyan
2. Go to **Menu > Settings > Misc. > WebSockets**
3. Check **"Start Receiver"**
4. Set **Receiving Port** to `8000` (default)
5. Click **Apply** and restart VNyan

### 2. Create Basic Node Graphs

#### A. Emotion Control Node Graph

1. Open **Menu > Node Graphs**
2. Create a new node graph called **"EmotionControl"**
3. Add the following nodes:

```
WebSocket CALLBACK Node
├── Command Text: "HappyFace"
├── Trigger: Facial Expression > Happy Face
└── Connect to: Face Expression Trigger

WebSocket CALLBACK Node  
├── Command Text: "SadFace"
├── Trigger: Facial Expression > Sad Face
└── Connect to: Face Expression Trigger

WebSocket CALLBACK Node
├── Command Text: "AngryFace"
├── Trigger: Facial Expression > Angry Face
└── Connect to: Face Expression Trigger

WebSocket CALLBACK Node
├── Command Text: "SurprisedFace"
├── Trigger: Facial Expression > Surprised Face
└── Connect to: Face Expression Trigger
```

#### B. Action Control Node Graph

1. Create another node graph called **"ActionControl"**
2. Add these nodes:

```
WebSocket CALLBACK Node
├── Command Text: "ThrowItem"
├── Trigger: Action > Throw Item
└── Connect to: Item Spawner

WebSocket CALLBACK Node
├── Command Text: "SpawnParticles"
├── Trigger: Particle Effect > Hearts
└── Connect to: Particle System

WebSocket CALLBACK Node
├── Command Text: "PlayAnimation"
├── Trigger: Animation > Custom Animation
└── Connect to: Animation Player
```

### 3. Advanced Node Graph Examples

#### C. Emotion with Particles Node Graph

```
WebSocket CALLBACK Node ("HappyFace")
├── Output 1 → Face Expression (Happy)
├── Output 2 → Particle Effect (Hearts, 3s duration)
└── Output 3 → Sound Effect (Happy sound)

WebSocket CALLBACK Node ("ExcitedFace")
├── Output 1 → Face Expression (Excited)
├── Output 2 → Animation (Bounce)
├── Output 3 → Particle Effect (Stars, 2s duration)
└── Output 4 → Physics (Energy boost)
```

#### D. Background Behaviors Node Graph

```
WebSocket CALLBACK Node ("BreathingAnimation")
├── Input: Phase (float)
├── Input: Intensity (float)
└── Output → Chest Animation (Breathing)

WebSocket CALLBACK Node ("EyeMovement")
├── Input: Direction (string)
├── Input: Intensity (float)
└── Output → Eye Tracking (Random)

WebSocket CALLBACK Node ("IdleSway")
├── Input: Phase (float)
├── Input: Amplitude (float)
└── Output → Body Animation (Subtle sway)
```

## 🎯 Advanced Features

### Custom Command Examples

Z-Waif sends these WebSocket commands to VNyan:

```json
{
  "command": "HappyFace",
  "parameters": {
    "intensity": 1.0,
    "duration": 2.0,
    "emotion_type": "happy"
  },
  "intensity": 1.0,
  "duration": 2.0
}
```

### Node Graph Triggers

| Z-Waif Command | VNyan Node Graph Trigger | Description |
|---------------|-------------------------|-------------|
| `HappyFace` | Happy facial expression | Shows happiness |
| `SadFace` | Sad facial expression | Shows sadness |
| `AngryFace` | Angry facial expression | Shows anger |
| `SurprisedFace` | Surprised expression | Shows surprise |
| `ThrowItem` | Throw item action | Throws virtual item |
| `SpawnParticles` | Particle effect | Creates visual effects |
| `PlayAnimation` | Custom animation | Plays avatar animation |
| `BreathingAnimation` | Breathing loop | Subtle chest movement |
| `EyeMovement` | Eye tracking | Random eye movement |

### Physics Effects

```
WebSocket CALLBACK Node ("PhysicsEffect")
├── Input: effect_type ("bounce", "shake", "sway")
├── Input: strength (0.0 - 2.0)
└── Output → Physics System
```

## 🛠️ VNyan SDK Integration

### Creating Custom VNyan Plugins

1. Download **VNyan SDK** from the VNyan itch.io page
2. Extract to your VNyan installation folder
3. Use the **VNyan Example Plugin** as a template

#### Example C# Plugin Code:

```csharp
using VNyanSDK;

public class ZWaifEmotionPlugin : VNyanPlugin
{
    public override void OnLoad()
    {
        // Register emotion callbacks
        RegisterCommand("ZWaifHappy", OnHappyEmotion);
        RegisterCommand("ZWaifSad", OnSadEmotion);
        RegisterCommand("ZWaifAngry", OnAngryEmotion);
    }
    
    private void OnHappyEmotion(CommandData data)
    {
        float intensity = data.GetFloat("intensity", 1.0f);
        float duration = data.GetFloat("duration", 2.0f);
        
        // Trigger happy facial expression
        TriggerFacialExpression("Happy", intensity, duration);
        
        // Add particle effects for high intensity
        if (intensity > 0.7f)
        {
            SpawnParticles("Hearts", duration * 0.5f);
        }
    }
    
    private void OnSadEmotion(CommandData data)
    {
        float intensity = data.GetFloat("intensity", 1.0f);
        TriggerFacialExpression("Sad", intensity);
        
        // Add tear effects for high intensity
        if (intensity > 0.8f)
        {
            SpawnParticles("Tears", 1.0f);
        }
    }
}
```

## 🎨 Customization Options

### Facial Expressions

Map Z-Waif emotions to your VRM model's blend shapes:

```
Happy → Blend Shape "Joy" (100%)
Sad → Blend Shape "Sorrow" (100%) 
Angry → Blend Shape "Angry" (100%)
Surprised → Blend Shape "Surprised" (100%)
Embarrassed → Blend Shape "Blush" (80%)
```

### Custom Animations

Create MMD animations for emotions:

1. Import your avatar into MMD
2. Create emotion keyframes
3. Export as .vmd file
4. Import into VNyan
5. Link to WebSocket callbacks

### Particle Effects

Configure particle systems:

```
Hearts: For love/happy emotions
Stars: For excited/amazed emotions  
Sparkles: For magical/wonder emotions
Sweat Drops: For embarrassed emotions
Question Marks: For confused emotions
Exclamation Marks: For surprised emotions
```

## 🔧 Troubleshooting

### Common Issues

1. **WebSocket not connecting**
   - Check VNyan WebSocket server is enabled
   - Verify port 8000 is not blocked by firewall
   - Restart VNyan and Z-Waif

2. **Node graphs not triggering**
   - Ensure WebSocket CALLBACK nodes have exact command text
   - Check node graph is saved and enabled
   - Verify connections between nodes

3. **Commands not working**
   - Check Z-Waif logs for connection status
   - Test with VNyan's built-in WebSocket tester
   - Verify JSON format of commands

### Debug Mode

Enable debug logging in Z-Waif's `.env` file:

```bash
VNYAN_DEBUG_MODE=true
VNYAN_LOG_COMMANDS=true
```

### Performance Optimization

- Limit particle effects duration
- Use efficient blend shapes
- Optimize physics calculations
- Monitor VNyan's performance tab

## 📱 Stream Integration

### OBS Integration

1. Add VNyan as source in OBS
2. Enable transparency for overlay effects
3. Use VNyan's NDI output for quality streaming

### Chat Integration

Connect VNyan emotions to chat events:

```
!happy → Trigger HappyFace command
!sad → Trigger SadFace command  
!throw → Trigger ThrowItem command
!party → Trigger ExcitedFace + Particles
```

## 🎯 Next Steps

1. **Test Basic Setup**: Verify WebSocket connection and basic emotions
2. **Customize Expressions**: Map emotions to your avatar's blend shapes
3. **Add Particle Effects**: Create visual feedback for emotions
4. **Create Animations**: Design custom animations for actions
5. **Advanced Features**: Implement physics effects and complex behaviors

## 🔗 Resources

- [VNyan Official Documentation](https://suvidriel.itch.io/vnyan)
- [VNyan Discord Community](discord server link)
- [Z-Waif GitHub Repository](github link)
- [WebSocket API Reference](websocket docs link)

---

**Note**: This integration requires VNyan 1.6+ and Z-Waif 2.2.1+ for full compatibility. Some features may require VNyan SDK for advanced customization. 