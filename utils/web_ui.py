import os
import random
import logging
import shutil
import threading
import time
from datetime import datetime, timedelta

import gradio
import gradio as gr
import main
import API.Oogabooga_Api_Support
import utils.logging
import utils.settings
import utils.hotkeys
import plotly.graph_objects as go
from utils.performance_metrics import get_system_metrics
from utils.personality_metrics import (
    get_personality_metrics,
    get_interaction_patterns,
    update_personality_weights,
    update_personality_config,
    PersonalityDimension
)
from utils.config import Config
from utils.error_boundary import ErrorBoundary
from utils.analytics import get_analytics
from utils.smart_home import get_smart_home
from utils.weather import get_weather_service
from utils.calendar_sync import get_calendar_service
from utils.memory_system import get_memory_system
from utils.diagnostics import get_diagnostics
from utils.emotion_analysis import get_emotion_analyzer
from utils.adaptive_learning import get_adaptive_learner
from utils.personality_evolution import get_personality_evolver
from utils.prompt_builder import get_prompt_builder
from utils.reaction_sets import get_reaction_manager
from utils.performance_optimizer import get_performance_registry
from utils.customization import get_customization
from utils.vtuber_controller import get_vtuber_controller
from utils.voice_style import get_voice_style_engine
from utils.plugin_system import get_plugin_manager
from utils.ui_navigation import parse_command, available_tabs
from utils.character_card import (
    active_card_name,
    get_character_card,
    list_cards,
    load_card_from_text,
    save_card_from_text,
    set_active_card,
)
from utils.streamer_behaviors import ALL_BEHAVIORS, get_behavior_director
from utils.cohost_banter import Cohost as _Cohost, get_cohost_manager
from utils.persona import build_persona_block
from utils import model_manager

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

@ErrorBoundary.system()
class VisualUI:
    def __init__(self):
        self.config = Config()
        self.config.load()
        self.preview_visible = False
        self.streaming = False
        
    def create_interface(self):
        with gr.Blocks(theme=gr.themes.Base(primary_hue=self.config.ui.primary_color)) as interface:
            with gr.Row():
                with gr.Column():
                    input_box = gr.Textbox(
                        placeholder="Type your message...",
                        show_label=False
                    )
                    with gr.Row():
                        send_btn = gr.Button(
                            "Send", 
                            variant="primary",
                            visible=self.config.ui.enable_send_button
                        )
                        reroll_btn = gr.Button("Reroll")
                        interrupt_btn = gr.Button("Stop")
                        
        return interface

based_theme = gr.themes.Base(
    primary_hue="fuchsia",
    secondary_hue="indigo",
    neutral_hue="zinc",

)


# Client-side helper: inject/update a <style> tag so theme changes apply live.
_APPLY_THEME_JS = """
(css) => {
  if (!css) return css;
  let el = document.getElementById('zw-theme');
  if (!el) { el = document.createElement('style'); el.id = 'zw-theme'; document.head.appendChild(el); }
  el.textContent = css;
  return css;
}
"""

with gr.Blocks(theme=based_theme, title="Z-Waif UI") as demo:

    gr.Markdown(
        """# Z-Waif

Use the **Navigate** bar below (voice or text) to jump between tabs.

**Groups:** 💬 Assistant (Chat, VTuber, Ensemble, Visual) · 
📊 Insights (Analytics, Emotion, Performance, Memory) · 
🏠 Automation (Smart Home, Weather & Calendar) · 
🎛️ Tools (Studio, Customize, Batch, Model / LLM, Diagnostics, Plugins) · 
⚙️ System (Settings, Character, Behaviours, Personality, Debug, Links, AI)"""
    )

    #
    # VOICE / TEXT NAVIGATION
    #

    with gr.Row():
        nav_input = gr.Textbox(
            label="Navigate (voice or text)",
            placeholder="e.g. open analytics, go to the memory tab, show me the plugins",
            scale=4,
        )
        nav_button = gr.Button("Go", scale=1)

    nav_status = gr.Textbox(label="Navigation", interactive=False, lines=1)

    try:
        nav_audio = gr.Audio(sources=["microphone"], type="filepath", label="Voice command (record, then stop)")
    except Exception:
        nav_audio = None

    #
    # CHAT
    #

    with gr.Tabs() as main_tabs:

        with gr.Tab("💬 Chat", id="chat"):

            #
            # Main Chatbox
            #

            chatbot = gr.Chatbot(height=540)
            msg = gr.Textbox()

            def respond(message, chat_history):
                # Smart home / weather / calendar commands take priority over chat.
                home_reply = None
                try:
                    home_reply = main.handle_assistant_command(message)
                except Exception as e:
                    logging.error(f"Assistant command failed: {e}")

                if home_reply:
                    chat_history.append((message, home_reply))
                    return "", API.Oogabooga_Api_Support.ooga_history[-30:]

                main.main_web_ui_chat(message)
                message_reply = API.Oogabooga_Api_Support.receive_via_oogabooga()
                chat_history.append((message, message_reply))
                return "", API.Oogabooga_Api_Support.ooga_history[-30:]

            def update_chat():
                if API.Oogabooga_Api_Support.currently_sending_message != "":
                    chat_combine = API.Oogabooga_Api_Support.ooga_history[-30:]
                    chat_combine.append([API.Oogabooga_Api_Support.currently_sending_message, ""])
                    return chat_combine[-30:]
                else:
                    return API.Oogabooga_Api_Support.ooga_history[-30:]

            msg.submit(respond, [msg, chatbot], [msg, chatbot])
            demo.load(update_chat, every=1, outputs=[chatbot])

            #
            # Basic Mic Chat
            #

            def recording_button_click():

                utils.hotkeys.speak_input_toggle_from_ui()

                return


            with gradio.Row():

                recording_button = gr.Button(value="Mic (Toggle)")
                recording_button.click(fn=recording_button_click)

                recording_checkbox_view = gr.Checkbox(label="Now Recording!")



            #
            # Buttons
            #

            with gradio.Row():

                def regenerate():
                    main.main_web_ui_next()
                    return

                def send_blank():
                    # Give us some feedback
                    print("\nSending blank message...\n")

                    # Send the blank
                    main.main_web_ui_chat("")
                    return

                def undo():
                    main.main_undo()
                    return

                button_regen = gr.Button(value="Reroll")
                button_blank = gr.Button(value="Send Blank")
                button_undo = gr.Button(value="Undo")

                button_regen.click(fn=regenerate)
                button_blank.click(fn=send_blank)
                button_undo.click(fn=undo)


            #
            # Autochat Settings
            #

            def autochat_button_click():

                utils.hotkeys.input_toggle_autochat_from_ui()

                return


            def change_autochat_sensitivity(autochat_sens):

                utils.hotkeys.input_change_listener_sensitivity_from_ui(autochat_sens)
                return


            with gradio.Row():

                autochat_button = gr.Button(value="Toggle Auto-Chat")
                autochat_button.click(fn=autochat_button_click)

                autochat_checkbox_view = gr.Checkbox(label="Auto-Chat Enabled")

                autochat_sensitivity_slider = gr.Slider(minimum=4, maximum=144, value=20, label="Auto-Chat Sensitivity")
                autochat_sensitivity_slider.change(fn=change_autochat_sensitivity, inputs=autochat_sensitivity_slider)



            def update_settings_view():
                return utils.hotkeys.get_speak_input(), utils.hotkeys.get_autochat_toggle()


            demo.load(update_settings_view, every=0.05,
                      outputs=[recording_checkbox_view, autochat_checkbox_view])

        #
        # PERFORMANCE METRICS
        #

        with gr.Tab("📈 Performance", id="performance"):
            with gr.Row():
                cpu_usage = gr.Label("CPU Usage: 0%")
                memory_usage = gr.Label("Memory Usage: 0%")

            def update_metrics():
                metrics = get_system_metrics()
                return (
                    f"CPU Usage: {metrics['cpu'][-1]:.1f}%",
                    f"Memory Usage: {metrics['memory'][-1]:.1f}%"
                )

            demo.load(update_metrics, every=2, outputs=[cpu_usage, memory_usage])

            # Performance Graph
            performance_plot = gr.Plot(label="System Performance")

            def update_plot():
                metrics = get_system_metrics()
                fig = go.Figure()
            
                fig.add_trace(go.Scatter(
                    x=metrics['time'],
                    y=metrics['cpu'],
                    name='CPU Usage (%)',
                    mode='lines'
                ))
            
                fig.add_trace(go.Scatter(
                    x=metrics['time'],
                    y=metrics['memory'],
                    name='Memory Usage (%)',
                    mode='lines'
                ))
            
                fig.update_layout(
                    title='System Performance',
                    xaxis_title='Time',
                    yaxis_title='Usage (%)',
                    yaxis_range=[0, 100]
                )
            
                return fig

            demo.load(update_plot, every=10, outputs=[performance_plot])

        #
        # EMOTION METRICS
        #

        with gr.Tab("❤️ Emotion", id="emotion"):
            with gr.Row():
                current_emotion = gr.Label("Current Emotion: Neutral")
                emotion_intensity = gr.Label("Intensity: 0%")

            def update_emotion_metrics():
                if API.Oogabooga_Api_Support.currently_sending_message:
                    emotion, intensity = API.Oogabooga_Api_Support.analyze_emotion(
                        API.Oogabooga_Api_Support.currently_sending_message
                    )
                    return (
                        f"Current Emotion: {emotion.title()}",
                        f"Intensity: {intensity*100:.1f}%"
                    )
                return "Current Emotion: Neutral", "Intensity: 0%"

            demo.load(update_emotion_metrics, every=1, outputs=[current_emotion, emotion_intensity])

            # Emotion Graph
            emotion_plot = gr.Plot(label="Emotion Analysis")

            def update_emotion_plot():
                messages = API.Oogabooga_Api_Support.ooga_history[-10:]  # Last 10 messages
                emotions = []
                intensities = []
                times = list(range(len(messages)))
            
                for msg in messages:
                    emotion, intensity = API.Oogabooga_Api_Support.analyze_emotion(msg[1])  # Analyze assistant responses
                    emotions.append(emotion)
                    intensities.append(intensity * 100)
            
                fig = go.Figure()
                fig.add_trace(go.Scatter(
                    x=times,
                    y=intensities,
                    name='Emotion Intensity',
                    mode='lines',
                    line=dict(color='fuchsia')
                ))
            
                fig.update_layout(
                    title='Emotion Intensity Over Time',
                    xaxis_title='Messages',
                    yaxis_title='Intensity (%)',
                    yaxis_range=[0, 100]
                )
            
                return fig

            demo.load(update_emotion_plot, every=5, outputs=[emotion_plot])

        #
        # ANALYTICS & EXPORT
        #

        with gr.Tab("📊 Analytics", id="analytics"):
            with gr.Row():
                analytics_total = gr.Label("Total Interactions: 0")
                analytics_users = gr.Label("Unique Users: 0")
                analytics_quality = gr.Label("Interaction Quality: 0%")

            with gr.Row():
                analytics_avg_time = gr.Label("Avg Response Time: n/a")
                analytics_topics = gr.Label("Top Topics: -")

            with gr.Row():
                analytics_emotion_plot = gr.Plot(label="Emotion Distribution")
                analytics_activity_plot = gr.Plot(label="Activity (Last 24h)")

            top_users_table = gr.Dataframe(
                headers=["Platform", "User", "Interactions"],
                label="Top Users",
                interactive=False,
            )

            with gr.Row():
                export_format = gr.Dropdown(
                    choices=["json", "csv", "markdown"], value="json", label="Export Format"
                )
                export_button = gr.Button(value="Export Conversations")
                export_status = gr.Textbox(label="Export Status", interactive=False)

            def update_analytics_view():
                analytics = get_analytics()
                insights = analytics.get_insights()

                total = insights["total_interactions"]
                users = insights["unique_users"]
                quality = insights["interaction_quality"] * 100
                avg_time = insights["avg_response_time"]

                topics = insights.get("top_topics", [])
                topics_str = ", ".join(
                    f"{topic['topic']} ({topic['count']})" for topic in topics[:8]
                ) or "-"

                emotion_dist = insights.get("emotion_distribution") or {"neutral": 0}
                emotion_fig = go.Figure(data=[go.Pie(
                    labels=list(emotion_dist.keys()),
                    values=list(emotion_dist.values()),
                    hole=0.3,
                )])
                emotion_fig.update_layout(title="Emotion Distribution")

                activity = insights.get("activity_last_24h", [])
                activity_fig = go.Figure()
                activity_fig.add_trace(go.Bar(
                    x=list(range(len(activity))), y=activity, name="Interactions"
                ))
                activity_fig.update_layout(
                    title="Interactions (Last 24 Hours)",
                    xaxis_title="Hours Ago (oldest -> newest)",
                    yaxis_title="Count",
                )

                rows = [
                    [user["platform"], user["username"], user["interactions"]]
                    for user in insights["engagement"]["top_users"]
                ]

                avg_time_label = f"Avg Response Time: {avg_time:.2f}s" if avg_time else "Avg Response Time: n/a"

                return (
                    f"Total Interactions: {total}",
                    f"Unique Users: {users}",
                    f"Interaction Quality: {quality:.1f}%",
                    avg_time_label,
                    f"Top Topics: {topics_str}",
                    emotion_fig,
                    activity_fig,
                    rows,
                )

            demo.load(
                update_analytics_view,
                every=10,
                outputs=[
                    analytics_total,
                    analytics_users,
                    analytics_quality,
                    analytics_avg_time,
                    analytics_topics,
                    analytics_emotion_plot,
                    analytics_activity_plot,
                    top_users_table,
                ],
            )

            def export_conversations(export_fmt):
                try:
                    path = get_analytics().export(fmt=export_fmt)
                    return f"Exported to: {path}"
                except Exception as e:
                    return f"Export failed: {e}"

            export_button.click(
                fn=export_conversations, inputs=export_format, outputs=export_status
            )

        #
        # SMART HOME
        #

        with gr.Tab("🏠 Smart Home", id="smart_home"):
            home_status = gr.Label("Providers: ...")

            with gr.Row():
                scene_buttons = {}
                for scene_name in get_smart_home().scenes:
                    scene_buttons[scene_name] = gr.Button(value=scene_name.title())

            home_command = gr.Textbox(
                label="Command",
                placeholder="e.g. turn on the lights / dim the lights / play lofi / scene party",
            )
            home_command_button = gr.Button(value="Send Command")
            home_result = gr.Textbox(label="Result", interactive=False, lines=3)

            def apply_scene_click(scene_name):
                try:
                    results = get_smart_home().apply_scene(scene_name)
                    if not results:
                        return f"Unknown scene: {scene_name}"
                    return "\n".join(result.summary() for result in results)
                except Exception as e:
                    return f"Error: {e}"

            for scene_name, button in scene_buttons.items():
                button.click(fn=lambda name=scene_name: apply_scene_click(name), outputs=home_result)

            def run_home_command(text):
                try:
                    reply = get_smart_home().handle_text_command(text)
                    return reply or "Not a recognised home command."
                except Exception as e:
                    return f"Error: {e}"

            home_command_button.click(fn=run_home_command, inputs=home_command, outputs=home_result)
            home_command.submit(fn=run_home_command, inputs=home_command, outputs=home_result)

            def update_home_status():
                try:
                    status = get_smart_home().status()
                    active = ", ".join(name for name, ok in status["providers"].items() if ok) or "dry-run only"
                    return f"Providers: {active} | Scenes: {', '.join(status['scenes'])}"
                except Exception as e:
                    return f"Smart Home error: {e}"

            demo.load(update_home_status, every=10, outputs=[home_status])

        #
        # WEATHER & CALENDAR
        #

        with gr.Tab("🌦️ Weather & Calendar", id="weather"):
            with gr.Row():
                weather_location = gr.Textbox(label="Location", placeholder="e.g. London (blank = default)")
                weather_button = gr.Button(value="Get Weather")

            weather_output = gr.Textbox(label="Weather", interactive=False, lines=4)

            calendar_output = gr.Textbox(label="Upcoming Events", interactive=False, lines=6)
            calendar_button = gr.Button(value="Refresh Calendar")

            def _fmt_temp(value):
                return "{0:.0f}".format(value) if isinstance(value, (int, float)) else "?"

            def fetch_weather(location):
                try:
                    result = get_weather_service().get_weather(location or None, force=True)
                    if not result.ok:
                        return "Unavailable: {0}".format(result.detail)
                    lines = [result.one_line(), ""]
                    for day in result.daily[:3]:
                        lines.append("{0}: {1} {2} ({3}-{4}°C)".format(
                            day.get("date"), day.get("emoji"), day.get("description"),
                            _fmt_temp(day.get("min")), _fmt_temp(day.get("max")),
                        ))
                    return "\n".join(lines)
                except Exception as e:
                    return "Error: {0}".format(e)

            weather_button.click(fn=fetch_weather, inputs=weather_location, outputs=weather_output)

            def fetch_calendar():
                try:
                    return get_calendar_service().handle_text_command("calendar") or "No calendar configured."
                except Exception as e:
                    return "Error: {0}".format(e)

            calendar_button.click(fn=fetch_calendar, outputs=calendar_output)

            def initial_info():
                try:
                    weather_text = get_weather_service().summary()
                except Exception as e:
                    weather_text = "Weather error: {0}".format(e)
                try:
                    calendar_text = get_calendar_service().handle_text_command("calendar") or "No calendar configured."
                except Exception as e:
                    calendar_text = "Calendar error: {0}".format(e)
                return weather_text, calendar_text

            demo.load(initial_info, every=300, outputs=[weather_output, calendar_output])

        #
        # MEMORY
        #

        with gr.Tab("🧠 Memory", id="memory"):
            memory_stats = gr.Label("Memories: ...")

            with gr.Row():
                memory_query = gr.Textbox(label="Recall", placeholder="search memories...")
                memory_recall_button = gr.Button(value="Recall")

            memory_results = gr.Textbox(label="Memories", interactive=False, lines=8)
            memory_prune_button = gr.Button(value="Prune now")

            def update_memory_stats():
                try:
                    stats = get_memory_system().stats()
                    categories = ", ".join(
                        "{0}:{1}".format(key, value) for key, value in stats["by_category"].items() if value
                    ) or "none"
                    priorities = ", ".join(
                        "{0}:{1}".format(key, value) for key, value in stats["by_priority"].items()
                    ) or "none"
                    return "Total: {0} | pinned: {1} | {2} | priorities: {3}".format(
                        stats["total"], stats["pinned"], categories, priorities
                    )
                except Exception as e:
                    return "Memory error: {0}".format(e)

            def recall_memories(query):
                try:
                    items = get_memory_system().recall(query, limit=8)
                    if not items:
                        return "No matching memories."
                    return "\n".join(
                        "[{0}] ({1}/{2}) {3}".format(item.priority(), item.category, item.subject, item.content)
                        for item in items
                    )
                except Exception as e:
                    return "Error: {0}".format(e)

            def prune_memories():
                try:
                    removed = get_memory_system().prune()
                    return "Pruned: " + ", ".join("{0}={1}".format(k, v) for k, v in removed.items())
                except Exception as e:
                    return "Error: {0}".format(e)

            memory_recall_button.click(fn=recall_memories, inputs=memory_query, outputs=memory_results)
            memory_query.submit(fn=recall_memories, inputs=memory_query, outputs=memory_results)
            memory_prune_button.click(fn=prune_memories, outputs=memory_results)
            demo.load(update_memory_stats, every=15, outputs=[memory_stats])

        #
        # DIAGNOSTICS
        #

        with gr.Tab("🩺 Diagnostics", id="diagnostics"):
            diag_summary = gr.Textbox(label="Health & Tests", interactive=False, lines=14)

            with gr.Row():
                diag_button = gr.Button(value="Run Health Check")
                diag_test_button = gr.Button(value="Run Test Suite")

            def run_health_check():
                try:
                    report = get_diagnostics().run_health_checks()
                    lines = [report.summary]
                    for check in report.checks:
                        lines.append("[{0}] {1}: {2}".format(check.status, check.name, check.detail))
                    return "\n".join(lines)
                except Exception as e:
                    return "Error: {0}".format(e)

            def run_test_suite():
                try:
                    result = get_diagnostics().run_tests()
                    detail = "Tests run: {0} | ok: {1} | failures: {2} | errors: {3} | {4}s".format(
                        result.get("tests_run"), result.get("ok"),
                        len(result.get("failures", [])), len(result.get("errors", [])),
                        result.get("duration_s"),
                    )
                    problems = list(result.get("failures", [])) + list(result.get("errors", []))
                    if problems:
                        detail += "\n" + "\n".join(problems)
                    return detail
                except Exception as e:
                    return "Error: {0}".format(e)

            legacy_button = gr.Button(value="Legacy modules")
            legacy_output = gr.Textbox(label="Legacy modules", interactive=False, lines=10)

            def legacy_report():
                try:
                    from utils.legacy_integration import get_legacy_registry

                    status = get_legacy_registry().status()
                    lines = ["initialized={0} loaded={1}/{2}".format(
                        status["initialized"], status["loaded"], status["total"]
                    )]
                    for entry in status["entries"]:
                        flag = "ok" if entry["loaded"] else ("lazy" if entry["lazy"] else "pending")
                        if entry["error"]:
                            flag = "error"
                        suffix = (" - " + entry["error"]) if entry["error"] else ""
                        lines.append("{0} [{1}] {2}{3}".format(entry["name"], entry["category"], flag, suffix))
                    return "\n".join(lines)
                except Exception as e:
                    return "Error: {0}".format(e)

            legacy_button.click(fn=legacy_report, outputs=legacy_output)

            diag_button.click(fn=run_health_check, outputs=diag_summary)
            diag_test_button.click(fn=run_test_suite, outputs=diag_summary)
            demo.load(run_health_check, every=30, outputs=diag_summary)

        #
        # AI ENHANCEMENTS
        #

        with gr.Tab("🤖 AI", id="ai"):
            ai_input = gr.Textbox(label="Analyse text", placeholder="type something emotional...")
            ai_button = gr.Button(value="Analyse Emotion")
            ai_output = gr.Textbox(label="Emotion Analysis", interactive=False, lines=3)

            personality_view = gr.Label("Personality: ...")
            adaptive_view = gr.Textbox(label="Adaptive Suggestions", interactive=False, lines=6)
            ai_learn_button = gr.Button(value="Re-learn Now")

            def analyse_ai_text(text):
                try:
                    analysis = get_emotion_analyzer().analyze(text)
                    return "{0} | confidence {1:.2f} | intensity {2:.2f} | valence {3:+.2f} | arousal {4:+.2f}\n{5}".format(
                        analysis.emotion, analysis.confidence, analysis.intensity,
                        analysis.valence, analysis.arousal, analysis.to_prompt_hint(),
                    )
                except Exception as e:
                    return "Error: {0}".format(e)

            def personality_status():
                try:
                    status = get_personality_evolver().status()
                    traits = ", ".join("{0}:{1:.2f}".format(name, value) for name, value in status["traits"].items())
                    return "Dominant: {0} | {1}".format(status["dominant"], traits)
                except Exception as e:
                    return "Personality error: {0}".format(e)

            def adaptive_status():
                try:
                    return "\n".join(get_adaptive_learner().suggestions())
                except Exception as e:
                    return "Error: {0}".format(e)

            ai_button.click(fn=analyse_ai_text, inputs=ai_input, outputs=ai_output)
            ai_learn_button.click(fn=adaptive_status, outputs=adaptive_view)
            demo.load(personality_status, every=15, outputs=[personality_view])
            demo.load(adaptive_status, every=30, outputs=[adaptive_view])

        #
        # STUDIO (prompt engineering + reactions + performance)
        #

        with gr.Tab("🎛️ Studio", id="studio"):
            with gr.Row():
                studio_template = gr.Dropdown(
                    choices=[template.id for template in get_prompt_builder().templates()],
                    value="chat",
                    label="Prompt template",
                )
                studio_message = gr.Textbox(label="Test message", value="hello there!")

            studio_build = gr.Button(value="Preview Prompt")
            studio_prompt = gr.Textbox(label="Assembled prompt", interactive=False, lines=12)

            with gr.Row():
                studio_emotion = gr.Textbox(label="Test emotion", value="happy")
                studio_trigger = gr.Button(value="Preview Reactions")

            studio_reactions = gr.Textbox(label="Matching reactions", interactive=False, lines=5)

            perf_button = gr.Button(value="Performance Report")
            perf_output = gr.Textbox(label="Timings (slowest first)", interactive=False, lines=8)

            def preview_prompt(template_id, message):
                try:
                    built = get_prompt_builder().build(
                        template_id or "chat",
                        {
                            "persona": "You are {0}.".format(main.char_name or "an AI assistant"),
                            "personality": get_personality_evolver().prompt_block(),
                            "profile": "Test user profile.",
                            "memory": "- likes minecraft",
                            "environment": main.get_environment_context(),
                            "history": "No previous chat history.",
                            "username": "tester",
                            "message": message or "hello",
                        },
                        token_budget=1000,
                    )
                    header = "[tokens={0} included={1} dropped={2}]".format(
                        built.tokens, built.included, built.dropped
                    )
                    return header + "\n\n" + built.text
                except Exception as e:
                    return "Error: {0}".format(e)

            def preview_reactions(emotion):
                try:
                    fired = get_reaction_manager().resolve(
                        emotion or "neutral", text="", source="studio", intensity=0.6
                    )
                    if not fired:
                        return "No reactions matched."
                    return "\n".join(
                        "{0}: {1} (rule {2})".format(item.reaction.type, item.reaction.value, item.rule_id)
                        for item in fired
                    )
                except Exception as e:
                    return "Error: {0}".format(e)

            def performance_report():
                try:
                    from utils.performance_optimizer import full_metrics_report

                    report = full_metrics_report()
                    system = report.get("system", {})
                    lines = ["CPU: {0}% | Memory: {1}% | timed functions: {2}".format(
                        system.get("cpu_percent"), system.get("memory_percent"), report.get("total_functions")
                    )]
                    for row in report.get("slowest", []):
                        lines.append("{0}: avg {1}ms, max {2}ms, calls {3}".format(
                            row["name"], row["average_ms"], row["max_ms"], row["calls"]
                        ))
                    if len(lines) == 1:
                        lines.append("No timings recorded yet.")
                    return "\n".join(lines)
                except Exception as e:
                    return "Error: {0}".format(e)

            studio_build.click(fn=preview_prompt, inputs=[studio_template, studio_message], outputs=studio_prompt)
            studio_trigger.click(fn=preview_reactions, inputs=studio_emotion, outputs=studio_reactions)
            perf_button.click(fn=performance_report, outputs=perf_output)

        #
        # CUSTOMIZE (theme / voice pack / appearance)
        #

        with gr.Tab("🎚️ Customize", id="customize"):
            customization_status = gr.Textbox(label="Active", interactive=False, lines=2)

            with gr.Row():
                theme_dropdown = gr.Dropdown(
                    choices=get_customization().list_themes(),
                    value=get_customization().status()["theme"],
                    label="UI Theme",
                )
                apply_theme_button = gr.Button(value="Set Theme")

            theme_css_output = gr.Textbox(label="Theme CSS (copy into your custom CSS)", interactive=False, lines=8)

            with gr.Row():
                voice_dropdown = gr.Dropdown(
                    choices=get_customization().list_voice_packs(),
                    value=get_customization().status()["voice_pack"],
                    label="Voice Pack",
                )
                apply_voice_button = gr.Button(value="Set Voice Pack")

            with gr.Row():
                appearance_dropdown = gr.Dropdown(
                    choices=get_customization().list_appearance(),
                    value=get_customization().status()["appearance"],
                    label="Appearance Preset",
                )
                apply_appearance_button = gr.Button(value="Set Appearance")

            def customize_status_text():
                try:
                    status = get_customization().status()
                    return "Theme: {0} | Voice pack: {1} | Appearance: {2}".format(
                        status["theme"], status["voice_pack"], status["appearance"]
                    )
                except Exception as e:
                    return "Error: {0}".format(e)

            def apply_theme(theme_id):
                try:
                    get_customization().set_active_theme(theme_id)
                    return get_customization().active_theme_css()
                except Exception as e:
                    return "Error: {0}".format(e)

            def apply_voice(pack_id):
                try:
                    get_customization().set_active_voice_pack(pack_id)
                except Exception as e:
                    return "Error: {0}".format(e)
                return customize_status_text()

            def apply_appearance(preset_id):
                try:
                    get_customization().set_active_appearance(preset_id)
                except Exception as e:
                    return "Error: {0}".format(e)
                return customize_status_text()

            apply_theme_button.click(
            fn=apply_theme, inputs=theme_dropdown, outputs=theme_css_output
        ).then(fn=None, inputs=theme_css_output, js=_APPLY_THEME_JS)
            apply_voice_button.click(fn=apply_voice, inputs=voice_dropdown, outputs=customization_status)
            apply_appearance_button.click(fn=apply_appearance, inputs=appearance_dropdown, outputs=customization_status)
            demo.load(customize_status_text, every=15, outputs=customization_status)

        #
        # BATCH PROCESSING
        #

        with gr.Tab("📚 Batch", id="batch"):
            batch_input = gr.Textbox(label="Inputs (one per line)", lines=8,
                                     placeholder="Write one message per line to process in bulk...")
            batch_button = gr.Button(value="Process Batch")
            batch_output = gr.Textbox(label="Results", interactive=False, lines=12)

            def run_batch(text):
                lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
                if not lines:
                    return "Enter one message per line."
                try:
                    from utils.batch_processor import BatchProcessor

                    processor = BatchProcessor(max_workers=getattr(utils.settings, "BATCH_MAX_WORKERS", 4))
                    result = processor.process(lines, concurrency=2)
                    stats = result.stats()
                    out = ["Processed {0} | ok {1} | failed {2} | {3}s".format(
                        stats["total"], stats["succeeded"], stats["failed"], stats["total_seconds"]
                    )]
                    for item in result.items[:10]:
                        summary = item.output or item.error
                        out.append("[{0}] {1!r} -> {2}".format(item.index, item.input[:40], summary[:120]))
                    return "\n".join(out)
                except Exception as e:
                    return "Error: {0}".format(e)

            batch_button.click(fn=run_batch, inputs=batch_input, outputs=batch_output)

        #
        # VTUBER / STREAMING SCENE CONTROL
        #

        with gr.Tab("🎭 VTuber", id="vtuber"):
            vtuber_caps = gr.Textbox(label="Backend Capabilities", interactive=False, lines=6)

            with gr.Row():
                vtuber_background = gr.Textbox(label="Background / Scene", placeholder="beach")
                vtuber_bg_button = gr.Button(value="Switch Background")

            with gr.Row():
                vtuber_animation = gr.Textbox(label="Animation / Hotkey", placeholder="wave")
                vtuber_anim_button = gr.Button(value="Trigger Animation")

            with gr.Row():
                vtuber_model = gr.Textbox(label="Model", placeholder="model name or id")
                vtuber_model_button = gr.Button(value="Switch Model")

            vtuber_result = gr.Textbox(label="Result", interactive=False, lines=4)

            def vtuber_status():
                try:
                    caps = get_vtuber_controller().capabilities()
                    lines = []
                    for name, info in caps.items():
                        if name == "_merged":
                            continue
                        supported = [key for key, value in info.items() if key != "available" and value]
                        lines.append("{0}: available={1} supported={2}".format(
                            name, info.get("available"), supported or "none"
                        ))
                    return "\n".join(lines) or "No backends."
                except Exception as e:
                    return "Error: {0}".format(e)

            def do_background(name):
                result = get_vtuber_controller().switch_background(name or "")
                return "{0} ({1})".format("ok" if result.ok else "failed", result.backend or result.detail)

            def do_animation(name):
                result = get_vtuber_controller().trigger_animation(name or "")
                return "{0} ({1})".format("ok" if result.ok else "failed", result.backend or result.detail)

            def do_model(name):
                result = get_vtuber_controller().switch_model(name or "")
                return "{0} ({1})".format("ok" if result.ok else "failed", result.backend or result.detail)

            vtuber_bg_button.click(fn=do_background, inputs=vtuber_background, outputs=vtuber_result)
            vtuber_anim_button.click(fn=do_animation, inputs=vtuber_animation, outputs=vtuber_result)
            vtuber_model_button.click(fn=do_model, inputs=vtuber_model, outputs=vtuber_result)
            demo.load(vtuber_status, every=15, outputs=vtuber_caps)

        #
        # ENSEMBLE (multi-model mixing + voice styles)
        #

        with gr.Tab("🧩 Ensemble", id="ensemble"):
            ensemble_input = gr.Textbox(label="Prompt", value="Tell me something interesting!")
            ensemble_run = gr.Button(value="Run Ensemble")
            ensemble_output = gr.Textbox(label="Mixed Result", interactive=False, lines=12)

            voice_style_dropdown = gr.Dropdown(
                choices=get_voice_style_engine().status()["styles"],
                value=get_voice_style_engine().status()["active"],
                label="Voice Style",
            )
            voice_style_button = gr.Button(value="Set Voice Style")
            voice_style_status = gr.Textbox(label="Voice Style", interactive=False, lines=2)

            def run_ensemble(prompt):
                try:
                    result = main.ensemble_respond([{"role": "user", "content": prompt or "hello"}])
                    lines = ["Winner: {0} (strategy {1})".format(result["winner"], result["strategy"]), "", result["primary"]]
                    for alternate in result.get("alternates", []):
                        lines.append("")
                        lines.append("— {0}: {1}".format(alternate["name"], alternate["text"]))
                    return "\n".join(lines)
                except Exception as e:
                    return "Error: {0}".format(e)

            def set_voice_style(name):
                try:
                    engine = get_voice_style_engine()
                    ok = engine.set_active(name)
                    status = engine.status()
                    return "Voice style: {0} ({1})\nEnabled: {2} | styles: {3}".format(
                        name, "ok" if ok else "unknown", status["enabled"], ", ".join(status["styles"])
                    )
                except Exception as e:
                    return "Error: {0}".format(e)

            ensemble_run.click(fn=run_ensemble, inputs=ensemble_input, outputs=ensemble_output)
            voice_style_button.click(fn=set_voice_style, inputs=voice_style_dropdown, outputs=voice_style_status)

        #
        # PLUGINS
        #

        with gr.Tab("🔌 Plugins", id="plugins"):
            plugins_view = gr.Textbox(label="Installed Plugins", interactive=False, lines=10)

            with gr.Row():
                plugins_reload = gr.Button(value="Reload Plugins")
                plugins_refresh = gr.Button(value="Refresh")

            with gr.Row():
                plugin_name = gr.Textbox(label="Plugin name")
                plugin_grant = gr.Button(value="Grant user_data")

            plugins_status = gr.Textbox(label="Action", interactive=False, lines=2)

            def plugins_report():
                try:
                    status = get_plugin_manager().status()
                    if not status["plugins"]:
                        return "No plugins installed. Drop .py files into plugins/."
                    lines = []
                    for info in status["plugins"]:
                        granted = status["granted"].get(info["name"], [])
                        entry = "{0} v{1} | enabled={2} loaded={3} perms={4} granted={5}".format(
                            info["name"], info["version"], info["enabled"], info["loaded"],
                            ",".join(info["permissions"]) or "-", ",".join(granted) or "-",
                        )
                        if info.get("error"):
                            entry += " ERROR: {0}".format(info["error"])
                        lines.append(entry)
                    return "\n".join(lines)
                except Exception as e:
                    return "Error: {0}".format(e)

            def reload_plugins():
                try:
                    loaded = get_plugin_manager().load_all(force=True)
                    return "Reloaded {0} plugin(s).\n{1}".format(loaded, plugins_report())
                except Exception as e:
                    return "Error: {0}".format(e)

            def grant_plugin(name):
                try:
                    if not name:
                        return "Enter a plugin name."
                    get_plugin_manager().grant_permissions(name, ["user_data"])
                    return "Granted user_data to {0}.".format(name)
                except Exception as e:
                    return "Error: {0}".format(e)

            plugins_reload.click(fn=reload_plugins, outputs=plugins_view)
            plugins_refresh.click(fn=plugins_report, outputs=plugins_view)
            plugin_grant.click(fn=grant_plugin, inputs=plugin_name, outputs=plugins_status)
            demo.load(plugins_report, every=30, outputs=[plugins_view])

        #
        # MODEL / LLM  (load a local model - the same idea as Oobabooga)
        #

        with gr.Tab("🧠 Model / LLM", id="model"):

            gr.Markdown(
                "Load a **local model** onto your GPU - the same idea as loading a "
                "model in Oobabooga. Pick a discovered model (or paste an HF repo id "
                "/ folder path), load it, and it becomes the brain for **every** chat "
                "surface (WebUI, Discord, Twitch). You can also start Z-Waif's own "
                "OpenAI-compatible API server and point the app at it."
            )

            model_status = gr.Textbox(label="LLM / model status", interactive=False, lines=12)

            with gr.Row():
                model_refresh = gr.Button(value="Refresh status", variant="primary")

            with gr.Row():
                model_choice = gr.Dropdown(
                    label="Available local models", choices=[], allow_custom_value=True, scale=3
                )
                model_load_selected = gr.Button(value="Load selected", scale=1)

            with gr.Row():
                model_device = gr.Dropdown(label="Device", choices=["auto", "cuda", "cpu"], value="auto", scale=1)
                model_4bit = gr.Checkbox(label="Load in 4-bit", value=True, scale=1)
                model_8bit = gr.Checkbox(label="Load in 8-bit", value=False, scale=1)

            with gr.Row():
                model_path_box = gr.Textbox(
                    label="Or load from path / HF repo id",
                    placeholder="./models/Llama-3.2-3B-Instruct  or  meta-llama/Llama-3.2-1B",
                    scale=4,
                )
                model_load_path = gr.Button(value="Load from path", scale=1)

            with gr.Row():
                loaded_choice = gr.Dropdown(
                    label="Loaded models", choices=[], allow_custom_value=True, scale=3
                )
                model_set_active = gr.Button(value="Set active", scale=1)
                model_unload = gr.Button(value="Unload", scale=1)

            with gr.Accordion("Local API server (Oobabooga replacement)", open=False):
                with gr.Row():
                    server_host = gr.Textbox(label="Host", value="127.0.0.1", scale=2)
                    server_port = gr.Number(label="Port", value=5001, precision=0, scale=1)
                with gr.Row():
                    server_start = gr.Button(value="Start local API server")
                    server_point = gr.Button(value="Point app at local server")

            #
            # Oobabooga Model Management (for external Oobabooga server)
            #
            gr.Markdown("### 🔮 Oobabooga Model Management")
            gr.Markdown("Manage models on a running Oobabooga server. This connects to the Oobabooga API at the configured host/port.")

            with gr.Row():
                ooba_host = gr.Textbox(label="Oobabooga Host", value=os.environ.get("HOST_PORT", "127.0.0.1:5000"), scale=3)
                ooba_refresh = gr.Button(value="Refresh Oobabooga Models", scale=1)

            with gr.Row():
                ooba_model_choice = gr.Dropdown(label="Available Oobabooga Models", choices=[], allow_custom_value=True, scale=3)
                ooba_load_model = gr.Button(value="Load in Oobabooga", scale=1)

            with gr.Row():
                ooba_loaded_choice = gr.Dropdown(label="Loaded in Oobabooga", choices=[], allow_custom_value=True, scale=3)
                ooba_unload_model = gr.Button(value="Unload from Oobabooga", scale=1)

            ooba_action = gr.Textbox(label="Oobabooga Action", interactive=False, lines=3)

            def ooba_list_models(host):
                try:
                    import requests
                    url = "http://{0}/v1/engines/".format(host or "127.0.0.1:5000")
                    response = requests.get(url, timeout=5, verify=False)
                    if response.status_code == 200:
                        data = response.json()
                        return [item["id"] for item in data.get("data", [])]
                    return []
                except Exception as e:
                    return []

            def ooba_list_loaded(host):
                try:
                    import requests
                    # Oobabooga shows loaded models in the same endpoint with "object": "model" and status
                    url = "http://{0}/v1/engines/".format(host or "127.0.0.1:5000")
                    response = requests.get(url, timeout=5, verify=False)
                    if response.status_code == 200:
                        data = response.json()
                        loaded = []
                        for item in data.get("data", []):
                            if item.get("status") == "loaded" or item.get("object") == "model":
                                loaded.append(item["id"])
                        return loaded
                    return []
                except Exception as e:
                    return []

            def ooba_load_model_fn(host, model_name):
                try:
                    import requests
                    url = "http://{0}/v1/engines/{1}".format(host or "127.0.0.1:5000", model_name)
                    payload = {"action": "load"}
                    response = requests.post(url, json=payload, timeout=30, verify=False)
                    if response.status_code == 200:
                        return "Loaded '{0}' in Oobabooga.".format(model_name)
                    return "Failed to load: {0}".format(response.text)
                except Exception as e:
                    return "Error: {0}".format(e)

            def ooba_unload_model_fn(host, model_name):
                try:
                    import requests
                    url = "http://{0}/v1/engines/{1}".format(host or "127.0.0.1:5000", model_name)
                    payload = {"action": "unload"}
                    response = requests.post(url, json=payload, timeout=10, verify=False)
                    if response.status_code == 200:
                        return "Unloaded '{0}' from Oobabooga.".format(model_name)
                    return "Failed to unload: {0}".format(response.text)
                except Exception as e:
                    return "Error: {0}".format(e)

            def ooba_refresh_models(host):
                return (
                    gr.update(choices=ooba_list_models(host)),
                    gr.update(choices=ooba_list_loaded(host)),
                )

            ooba_refresh.click(fn=ooba_refresh_models, inputs=ooba_host, outputs=[ooba_model_choice, ooba_loaded_choice])
            ooba_load_model.click(fn=ooba_load_model_fn, inputs=[ooba_host, ooba_model_choice], outputs=ooba_action)
            ooba_unload_model.click(fn=ooba_unload_model_fn, inputs=[ooba_host, ooba_loaded_choice], outputs=ooba_action)

            model_action = gr.Textbox(label="Action", interactive=False, lines=3)

            def model_available_choices():
                try:
                    return [entry["name"] for entry in model_manager.scan_available_models()]
                except Exception:
                    return []

            def model_loaded_choices():
                try:
                    return [entry["name"] for entry in model_manager.loaded_models()]
                except Exception:
                    return []

            def model_status_text():
                try:
                    state = model_manager.status()
                except Exception as e:
                    return "Error: {0}".format(e)

                lines = [
                    "Active model: {0}".format(state["active"] or "(none)"),
                    "Models dir: {0}".format(state["models_dir"]),
                    "Local API server: {0}".format(
                        state["api_server"].get("url") if state["api_server"].get("running") else "stopped"
                    ),
                ]
                lines.append("Loaded models:")
                if state["loaded"]:
                    for entry in state["loaded"]:
                        lines.append("  - {0} [{1}] {2}".format(
                            entry["name"], entry["backend"],
                            "loaded" if entry["is_loaded"] else "not loaded",
                        ))
                else:
                    lines.append("  (none)")
                lines.append("Available models ({0}):".format(len(state["available"])))
                for entry in state["available"][:25]:
                    lines.append("  - {0}  ->  {1}".format(entry["name"], entry["path"]))
                try:
                    import utils.llm_provider as _llm_provider

                    provider_status = _llm_provider.get_llm_manager().status()
                    lines.append("Providers: " + ", ".join(
                        "{0}={1}".format(p["name"], "up" if p["health"] else "down")
                        for p in provider_status.get("providers", [])
                    ))
                except Exception:
                    pass
                return "\n".join(lines)

            def model_refresh_view():
                return (
                    gr.update(choices=model_available_choices()),
                    gr.update(choices=model_loaded_choices()),
                    model_status_text(),
                )

            def model_load_selected_fn(name, device, four, eight):
                if not name:
                    return "Pick a model (or use 'Load from path')."
                try:
                    result = model_manager.load_model(
                        name=name, device=device,
                        load_in_4bit=bool(four), load_in_8bit=bool(eight),
                    )
                    if result.get("ok"):
                        return "Loaded '{0}' from {1}. It is now the active brain.".format(
                            result["name"], result["path"])
                    return "Failed to load '{0}': {1}".format(name, result.get("error"))
                except Exception as e:
                    return "Error: {0}".format(e)

            def model_load_path_fn(path, device, four, eight):
                if not path or not path.strip():
                    return "Enter a folder path or HF repo id first."
                try:
                    result = model_manager.load_model(
                        path=path.strip(), device=device,
                        load_in_4bit=bool(four), load_in_8bit=bool(eight),
                    )
                    if result.get("ok"):
                        return "Loaded '{0}' from {1}. It is now the active brain.".format(
                            result["name"], result["path"])
                    return "Failed to load '{0}': {1}".format(path, result.get("error"))
                except Exception as e:
                    return "Error: {0}".format(e)

            def model_set_active_fn(name):
                if not name:
                    return "Pick a loaded model first."
                ok = model_manager.set_active(name)
                return ("'{0}' is now the active model.".format(name) if ok
                        else "No loaded model named '{0}'.".format(name))

            def model_unload_fn(name):
                try:
                    ok = model_manager.unload_model(name or None)
                    return ("Unloaded '{0}'.".format(name) if ok else "Nothing to unload.")
                except Exception as e:
                    return "Error: {0}".format(e)

            def model_start_server_fn(host, port):
                try:
                    result = model_manager.start_api_server(host or "127.0.0.1", int(port or 5001))
                except Exception as e:
                    return "Error: {0}".format(e)
                if result.get("error"):
                    return "Could not start server: {0}".format(result["error"])
                if result.get("running"):
                    return "Local LLM API server running on http://{0}:{1}".format(
                        result["host"], result["port"])
                return "Server did not start."

            def model_point_app_fn(host, port):
                uri = model_manager.point_app_at_local_server(host or "127.0.0.1", int(port or 5001))
                return ("App now targets the local API at {0}".format(uri) if uri
                        else "Could not repoint the app at the local server.")

            model_refresh.click(
                fn=model_refresh_view,
                outputs=[model_choice, loaded_choice, model_status],
            )
            model_load_selected.click(
                fn=model_load_selected_fn,
                inputs=[model_choice, model_device, model_4bit, model_8bit],
                outputs=model_action,
            ).then(
                fn=model_refresh_view,
                outputs=[model_choice, loaded_choice, model_status],
            )
            model_load_path.click(
                fn=model_load_path_fn,
                inputs=[model_path_box, model_device, model_4bit, model_8bit],
                outputs=model_action,
            ).then(
                fn=model_refresh_view,
                outputs=[model_choice, loaded_choice, model_status],
            )
            model_set_active.click(
                fn=model_set_active_fn, inputs=loaded_choice, outputs=model_action
            ).then(
                fn=model_refresh_view,
                outputs=[model_choice, loaded_choice, model_status],
            )
            model_unload.click(
                fn=model_unload_fn, inputs=loaded_choice, outputs=model_action
            ).then(
                fn=model_refresh_view,
                outputs=[model_choice, loaded_choice, model_status],
            )
            server_start.click(
                fn=model_start_server_fn, inputs=[server_host, server_port], outputs=model_action
            )
            server_point.click(
                fn=model_point_app_fn, inputs=[server_host, server_port], outputs=model_action
            )
            demo.load(model_refresh_view, outputs=[model_choice, loaded_choice, model_status])

            #
            # Personal Model (Fine-tuned / LoRA) - LM Studio equivalent
            #
            gr.Markdown("### 🎭 Personal Model (Fine-tuned)")
            gr.Markdown("Configure a personal fine-tuned model (base model + optional LoRA adapter). This works like LM Studio - load once, serve via the local API server.")

            with gr.Row():
                personal_base_model = gr.Textbox(
                    label="Base Model (HF repo or path)",
                    value=os.environ.get("ZW_PERSONAL_BASE_MODEL", "distilgpt2"),
                    scale=3,
                )
                personal_adapter = gr.Textbox(
                    label="LoRA Adapter Path",
                    value=os.environ.get("ZW_PERSONAL_ADAPTER_PATH", "personal_lora_adapter"),
                    scale=3,
                )

            with gr.Row():
                personal_device = gr.Dropdown(label="Device", choices=["auto", "cuda", "cpu"], value="auto", scale=1)
                personal_4bit = gr.Checkbox(label="Load in 4-bit", value=True, scale=1)
                personal_8bit = gr.Checkbox(label="Load in 8-bit", value=False, scale=1)

            with gr.Row():
                personal_load = gr.Button(value="Load Personal Model", variant="primary", scale=1)
                personal_unload = gr.Button(value="Unload Personal Model", scale=1)
                personal_start_server = gr.Button(value="Start Personal API Server (LM Studio)", scale=1)

            personal_action = gr.Textbox(label="Personal Model Action", interactive=False, lines=3)

            def personal_load_fn(base, adapter, device, four, eight):
                try:
                    import API.personal_api as pa
                    # Update environment
                    os.environ["ZW_PERSONAL_BASE_MODEL"] = base or "distilgpt2"
                    os.environ["ZW_PERSONAL_ADAPTER_PATH"] = adapter or "personal_lora_adapter"
                    result = pa.load_personal_model(
                        device=device, load_in_4bit=bool(four), load_in_8bit=bool(eight)
                    )
                    if result.get("ok"):
                        return "Loaded personal model '{0}' from {1}.".format(result["name"], result["path"])
                    return "Failed to load: {0}".format(result.get("error"))
                except Exception as e:
                    return "Error: {0}".format(e)

            def personal_unload_fn():
                try:
                    import API.personal_api as pa
                    ok = pa.unload_personal_model()
                    return "Unloaded personal model." if ok else "No personal model loaded."
                except Exception as e:
                    return "Error: {0}".format(e)

            def personal_start_server_fn(host, port):
                try:
                    import API.personal_api as pa
                    thread = pa.start_personal_server(host or "127.0.0.1", int(port or 5001))
                    if thread:
                        return "Personal API server started on http://{0}:{1}".format(host or "127.0.0.1", port or 5001)
                    return "Failed to start server."
                except Exception as e:
                    return "Error: {0}".format(e)

            personal_load.click(
                fn=personal_load_fn,
                inputs=[personal_base_model, personal_adapter, personal_device, personal_4bit, personal_8bit],
                outputs=personal_action
            ).then(fn=model_refresh_view, outputs=[model_choice, loaded_choice, model_status])
            personal_unload.click(fn=personal_unload_fn, outputs=personal_action).then(fn=model_refresh_view, outputs=[model_choice, loaded_choice, model_status])
            personal_start_server.click(fn=personal_start_server_fn, inputs=[server_host, server_port], outputs=personal_action)

        #
        # VISUAL
        #

        if utils.settings.vision_enabled:
            with gr.Tab("🎨 Visual", id="visual"):

                #
                # Take / Retake Image
                #

                with gr.Row():
                    def take_image_button_click():
                        utils.hotkeys.view_image_from_ui()

                        return

                    take_image_button = gr.Button(value="Take / Send Image")
                    take_image_button.click(fn=take_image_button_click)


                #
                # Image Feed
                #

                with gr.Row():
                    def cam_use_image_feed_button_click():
                        utils.settings.cam_use_image_feed = not utils.settings.cam_use_image_feed

                        return


                    with gr.Row():
                        cam_use_image_feed_button = gr.Button(value="Check/Uncheck")
                        cam_use_image_feed_button.click(fn=cam_use_image_feed_button_click)

                        cam_use_image_feed_checkbox_view = gr.Checkbox(label="Use Image Feed (File Select)")


                #
                # Direct Talk
                #

                with gr.Row():
                    def cam_direct_talk_button_click():
                        utils.settings.cam_direct_talk = not utils.settings.cam_direct_talk

                        return


                    with gr.Row():
                        cam_direct_talk_button = gr.Button(value="Check/Uncheck")
                        cam_direct_talk_button.click(fn=cam_direct_talk_button_click)

                        cam_direct_talk_checkbox_view = gr.Checkbox(label="Direct Talk & Send")


                #
                # Reply After
                #

                with gr.Row():
                    def cam_reply_after_button_click():
                        utils.settings.cam_reply_after = not utils.settings.cam_reply_after

                        return


                    with gr.Row():
                        cam_reply_after_button = gr.Button(value="Check/Uncheck")
                        cam_reply_after_button.click(fn=cam_reply_after_button_click)

                        cam_reply_after_checkbox_view = gr.Checkbox(label="Post Reply / Reply After Image")



                #
                # Image Preview
                #

                with gr.Row():
                    def cam_image_preview_button_click():
                        utils.settings.cam_image_preview = not utils.settings.cam_image_preview

                        return


                    with gr.Row():
                        cam_image_preview_button = gr.Button(value="Check/Uncheck")
                        cam_image_preview_button.click(fn=cam_image_preview_button_click)

                        cam_image_preview_checkbox_view = gr.Checkbox(label="Preview before Sending")


                def update_visual_view():
                    return utils.settings.cam_use_image_feed, utils.settings.cam_direct_talk, utils.settings.cam_reply_after, utils.settings.cam_image_preview


                demo.load(update_visual_view, every=0.05,
                          outputs=[cam_use_image_feed_checkbox_view, cam_direct_talk_checkbox_view, cam_reply_after_checkbox_view, cam_image_preview_checkbox_view])

        #
        # SETTINGS
        #


        with gr.Tab("📇 Character", id="character"):
            char_status = gr.Textbox(label="Active Character", interactive=False, lines=4)

            with gr.Row():
                char_dropdown = gr.Dropdown(choices=list_cards(), value=(active_card_name() or None), label="Available cards")
                char_load = gr.Button(value="Load card")

            char_upload = gr.File(label="Upload card (.json / .yaml)")
            char_load_file = gr.Button(value="Load uploaded card")

            with gr.Row():
                char_name_input = gr.Textbox(label="Save as name")
                char_paste = gr.Textbox(label="Paste card (JSON / YAML)", lines=4)
            char_save = gr.Button(value="Save & Load pasted card")

            def character_status_text():
                try:
                    card = get_character_card(refresh=True)
                    tone = ", ".join("{0}:{1}".format(k, v) for k, v in card.tone_profile().items() if v) or "-"
                    body = (card.personality or card.description or "")[:300]
                    return "Active: {0} | Name: {1} | tone: {2}\n{3}".format(
                        active_card_name() or "(none)", card.name, tone, body
                    )
                except Exception as e:
                    return "Error: {0}".format(e)

            def apply_pasted_card(text, name):
                try:
                    if not (text or "").strip():
                        return "Paste a card first."
                    parsed = load_card_from_text(text)
                    save_name = (name or (parsed.name if parsed else "") or "card").strip()
                    path = save_card_from_text(save_name, text)
                    if not path:
                        return "Could not parse the card (expected JSON or YAML)."
                    return apply_card(save_name)
                except Exception as e:
                    return "Error: {0}".format(e)

            def apply_card_file(uploaded):
                try:
                    if not uploaded:
                        return "Upload a card file first."
                    path = uploaded if isinstance(uploaded, str) else getattr(uploaded, "name", str(uploaded))
                    with open(path, "r", encoding="utf-8", errors="replace") as handle:
                        text = handle.read()
                    name = path.replace("\\", "/").split("/")[-1].rsplit(".", 1)[0]
                    return apply_pasted_card(text, name)
                except Exception as e:
                    return "Error: {0}".format(e)

            def apply_card(name):
                try:
                    if not name:
                        return "Choose a card."
                    card = set_active_card(name)
                    if card is None:
                        return "Could not load '{0}'.".format(name)
                    try:
                        main.char_name = card.name
                    except Exception:
                        pass
                    get_behavior_director().refresh_card()
                    return character_status_text()
                except Exception as e:
                    return "Error: {0}".format(e)

            char_load.click(fn=apply_card, inputs=char_dropdown, outputs=char_status)
            char_load_file.click(fn=apply_card_file, inputs=char_upload, outputs=char_status)
            char_save.click(fn=apply_pasted_card, inputs=[char_paste, char_name_input], outputs=char_status)

            persona_preview = gr.Textbox(label="Persona prompt preview", interactive=False, lines=8)
            persona_preview_btn = gr.Button(value="Preview persona block")

            def preview_persona():
                try:
                    return build_persona_block(platform="webui")
                except Exception as e:
                    return "Error: {0}".format(e)

            persona_preview_btn.click(fn=preview_persona, outputs=persona_preview)

            demo.load(character_status_text, outputs=char_status)

        with gr.Tab("🎭 Behaviours", id="behaviors"):
            behavior_status = gr.Textbox(label="Mood & State", interactive=False, lines=2)
            behavior_toggles = gr.CheckboxGroup(
                choices=ALL_BEHAVIORS,
                value=[b for b in ALL_BEHAVIORS if get_behavior_director().enabled.get(b, True)],
                label="Enabled behaviours",
            )
            behavior_apply = gr.Button(value="Apply toggles")

            with gr.Row():
                behavior_force_name = gr.Dropdown(choices=ALL_BEHAVIORS, value="banter", label="Force behaviour")
                behavior_force = gr.Button(value="Get directive")

            with gr.Row():
                karaoke_song = gr.Textbox(label="Karaoke song", placeholder="song name or search")
                karaoke_start = gr.Button(value="Start")
                karaoke_stop = gr.Button(value="Stop")

            behavior_directive = gr.Textbox(label="Behaviour directive", interactive=False, lines=3)

            def behaviors_status_text():
                try:
                    status = get_behavior_director().status()
                    mood = status["mood"]
                    return "Mood: {0} | happiness {1:.2f} | energy {2:.2f} | irritation {3:.2f} | karaoke: {4}".format(
                        mood["label"], mood["happiness"], mood["energy"], mood["irritation"],
                        status["karaoke"]["active"],
                    )
                except Exception as e:
                    return "Error: {0}".format(e)

            def apply_behaviors(selected):
                try:
                    director = get_behavior_director()
                    for name in ALL_BEHAVIORS:
                        director.set_enabled(name, name in (selected or []))
                    return behaviors_status_text()
                except Exception as e:
                    return "Error: {0}".format(e)

            def force_behaviour(name):
                behaviour = get_behavior_director().force(name)
                return behaviour.directive if behaviour else "Unknown behaviour."

            def start_karaoke(song):
                get_behavior_director().karaoke.start(song or "a song")
                return behaviors_status_text()

            def stop_karaoke():
                get_behavior_director().karaoke.stop()
                return behaviors_status_text()

            behavior_apply.click(fn=apply_behaviors, inputs=behavior_toggles, outputs=behavior_status)
            behavior_force.click(fn=force_behaviour, inputs=behavior_force_name, outputs=behavior_directive)
            karaoke_start.click(fn=start_karaoke, inputs=karaoke_song, outputs=behavior_status)
            karaoke_stop.click(fn=stop_karaoke, outputs=behavior_status)

            gr.Markdown("### Co-host / twin banter")
            with gr.Row():
                cohost_name = gr.Textbox(label="Co-host name")
                cohost_card = gr.Textbox(label="Character card (optional)")
                cohost_item = gr.Textbox(label="Live2D item (optional)")
            with gr.Row():
                cohost_add = gr.Button(value="Add co-host")
                cohost_spawn = gr.Button(value="Spawn avatars")
            with gr.Row():
                cohost_banter_name = gr.Dropdown(
                    choices=[c.name for c in get_cohost_manager().list_cohosts()],
                    label="Co-host",
                    allow_custom_value=True,
                )
                cohost_banter_topic = gr.Textbox(label="Topic")
                cohost_banter_btn = gr.Button(value="Banter")
            cohost_transcript = gr.Textbox(label="Banter transcript", interactive=False, lines=8)

            def add_cohost(name, card_name, item):
                try:
                    if not name:
                        return "Enter a co-host name."
                    get_cohost_manager().add_cohost(_Cohost(
                        name=name, card_name=(card_name or name), avatar_item=(item or ""),
                    ))
                    return "Added co-host '{0}'.".format(name)
                except Exception as e:
                    return "Error: {0}".format(e)

            def spawn_cohosts():
                try:
                    results = get_cohost_manager().spawn_avatars()
                    if not results:
                        return "No co-hosts with an avatar item to load."
                    return "\n".join(
                        "{0} ({1})".format("ok" if result.ok else "failed", result.backend or result.detail)
                        for result in results
                    )
                except Exception as e:
                    return "Error: {0}".format(e)

            def run_banter(name, topic):
                try:
                    transcript = get_cohost_manager().banter(topic=topic or "", turns=3, cohost_name=(name or None))
                    if not transcript:
                        return "No co-host available."
                    return get_cohost_manager().transcript_text(transcript)
                except Exception as e:
                    return "Error: {0}".format(e)

            cohost_add.click(fn=add_cohost, inputs=[cohost_name, cohost_card, cohost_item], outputs=cohost_transcript)
            cohost_spawn.click(fn=spawn_cohosts, outputs=cohost_transcript)
            cohost_banter_btn.click(fn=run_banter, inputs=[cohost_banter_name, cohost_banter_topic], outputs=cohost_transcript)

            demo.load(behaviors_status_text, outputs=behavior_status)

        with gr.Tab("⚙️ Settings", id="settings"):

            #
            # Hotkeys
            #

            def hotkey_button_click():
                utils.settings.hotkeys_locked = not utils.settings.hotkeys_locked

                return


            with gr.Row():
                hotkey_button = gr.Button(value="Check/Uncheck")
                hotkey_button.click(fn=hotkey_button_click)

                hotkey_checkbox_view = gr.Checkbox(label="Disable Keyboard Shortcuts (Input Toggle Lock)")


            #
            # Shadowchats
            #

            with gr.Row():
                def shadowchats_button_click():
                    utils.settings.speak_shadowchats = not utils.settings.speak_shadowchats
                    return

                shadowchats_button = gr.Button(value="Check/Uncheck")
                shadowchats_button.click(fn=shadowchats_button_click)

                shadowchats_checkbox_view = gr.Checkbox(label="Speak Typed Chats / Shadow Chats", value=utils.settings.speak_shadowchats)


            #
            # Soft Reset
            #

            with gr.Row():
                def soft_reset_button_click():
                    API.Oogabooga_Api_Support.soft_reset()

                    return

                soft_reset_button = gr.Button(value="Chat Soft Reset")
                soft_reset_button.click(fn=soft_reset_button_click)


            #
            # Random Memory
            #

            with gr.Row():
                def random_memory_button_click():
                    main.main_memory_proc()

                    return

                soft_reset_button = gr.Button(value="Proc a Random Memory")
                soft_reset_button.click(fn=random_memory_button_click)


            #
            # Shadowchats
            #

            with gr.Row():
                def newline_cut_button_click():
                    utils.settings.newline_cut = not utils.settings.newline_cut

                    return


                with gr.Row():
                    newline_cut_button = gr.Button(value="Check/Uncheck")
                    newline_cut_button.click(fn=newline_cut_button_click)

                    newline_cut_checkbox_view = gr.Checkbox(label="Cutoff at Newlines (Double Enter)")


            #
            # Token Limit Slider
            #

            with gr.Row():

                def change_max_tokens(tokens_count):

                    utils.settings.max_tokens = tokens_count
                    return


                token_slider = gr.Slider(minimum=20, maximum=2048, value=utils.settings.max_tokens, label="Max Chat Tokens / Reply Length")
                token_slider.change(fn=change_max_tokens, inputs=token_slider)



            #
            # Alarm Time
            #

            def alarm_button_click(input_time):

                utils.settings.alarm_time = input_time

                print("\nAlarm time set as " + utils.settings.alarm_time + "\n")

                return


            with gr.Row():
                alarm_textbox = gr.Textbox(value=utils.settings.alarm_time, label="Alarm Time")

                alarm_button = gr.Button(value="Change Time")
                alarm_button.click(fn=alarm_button_click, inputs=alarm_textbox)


            #
            # Language Model Preset
            #

            def model_preset_button_click(input_text):

                utils.settings.model_preset = input_text

                print("\nChanged model preset to " + utils.settings.model_preset + "\n")

                return


            with gr.Row():
                model_preset_textbox = gr.Textbox(value=utils.settings.model_preset, label="Model Preset Name")

                model_preset_button = gr.Button(value="Change Model Preset")
                model_preset_button.click(fn=model_preset_button_click, inputs=model_preset_textbox)

            #
            # API Backend Configuration
            #
            gr.Markdown("### 🔌 API Backend Configuration")
            gr.Markdown("Select the AI backend to use. The app will automatically fall back to other available backends if the primary one is unreachable.")

            with gr.Row():
                api_backend_dropdown = gr.Dropdown(
                    choices=["Oobabooga", "Ollama", "Local", "Personal"],
                    value=os.environ.get("API_TYPE", "Oobabooga"),
                    label="Primary API Backend",
                    scale=2,
                )
                api_backend_set = gr.Button(value="Set Backend", scale=1)

            # Visual backend (for image processing)
            with gr.Row():
                visual_backend_dropdown = gr.Dropdown(
                    choices=["Oobabooga", "Ollama", "Local"],
                    value=os.environ.get("API_TYPE_VISUAL", "Oobabooga"),
                    label="Visual API Backend (Image Processing)",
                    scale=2,
                )
                visual_backend_set = gr.Button(value="Set Visual Backend", scale=1)

            with gr.Row():
                api_status_text = gr.Textbox(label="Backend Status", interactive=False, lines=4)

            def set_api_backend(backend_name):
                try:
                    if backend_name not in ["Oobabooga", "Ollama", "Local", "Personal"]:
                        return "Error: Invalid backend. Choose from: Oobabooga, Ollama, Local, Personal"

                    # Update environment variable for this session
                    os.environ["API_TYPE"] = backend_name

                    # Update the api_controller's API_TYPE
                    import API.api_controller as ac
                    ac.API_TYPE = backend_name

                    # Check connection status
                    connected = ac.is_api_type_connected(backend_name)
                    status = "✅ Connected" if connected else "❌ Not connected"

                    return "Primary backend set to: {0}\nStatus: {1}\n\nNote: Change takes effect on next request. Restart the app to make it persistent (or set API_TYPE in .env).".format(backend_name, status)
                except Exception as e:
                    return "Error: {0}".format(e)

            def refresh_api_status():
                try:
                    import API.api_controller as ac
                    lines = ["Current backend: {0}".format(ac.API_TYPE), ""]
                    for api_type in ["Oobabooga", "Ollama", "Local", "Personal"]:
                        connected = ac.is_api_type_connected(api_type)
                        status = "✅ Connected" if connected else "❌ Not connected"
                        marker = " ← ACTIVE" if api_type == ac.API_TYPE else ""
                        lines.append("{0}: {1}{2}".format(api_type, status, marker))

                    # Also show visual backend
                    lines.append("")
                    lines.append("Visual backend: {0}".format(ac.API_TYPE_VISUAL))
                    for api_type in ["Oobabooga", "Ollama", "Local"]:
                        connected = ac.is_api_type_connected(api_type)
                        status = "✅ Connected" if connected else "❌ Not connected"
                        marker = " ← ACTIVE" if api_type == ac.API_TYPE_VISUAL else ""
                        lines.append("  {0}: {1}{2}".format(api_type, status, marker))

                    return "\n".join(lines)
                except Exception as e:
                    return "Error: {0}".format(e)

            api_backend_set.click(fn=set_api_backend, inputs=api_backend_dropdown, outputs=api_status_text)
            api_backend_dropdown.change(fn=refresh_api_status, inputs=None, outputs=api_status_text)
            demo.load(refresh_api_status, outputs=api_status_text)

            def set_visual_backend(backend_name):
                try:
                    if backend_name not in ["Oobabooga", "Ollama", "Local"]:
                        return "Error: Invalid visual backend. Choose from: Oobabooga, Ollama, Local"

                    os.environ["API_TYPE_VISUAL"] = backend_name
                    import API.api_controller as ac
                    ac.API_TYPE_VISUAL = backend_name

                    connected = ac.is_api_type_connected(backend_name)
                    status = "✅ Connected" if connected else "❌ Not connected"

                    return "Visual backend set to: {0}\nStatus: {1}".format(backend_name, status)
                except Exception as e:
                    return "Error: {0}".format(e)

            visual_backend_set.click(fn=set_visual_backend, inputs=visual_backend_dropdown, outputs=api_status_text)
            visual_backend_dropdown.change(fn=refresh_api_status, inputs=None, outputs=api_status_text)


            def update_settings_view():

                return utils.settings.hotkeys_locked, utils.settings.speak_shadowchats, utils.settings.newline_cut


            demo.load(update_settings_view, every=0.05, outputs=[hotkey_checkbox_view, shadowchats_checkbox_view, newline_cut_checkbox_view])

        #
        # PERSONALITY ADJUSTMENTS
        #

        with gr.Tab("🧬 Personality", id="personality"):
            # Main Status Display
            with gr.Row():
                personality_status = gr.Label("Current Personality State")
                interaction_score = gr.Label("Interaction Score: 0")
                emotional_resonance = gr.Label("Emotional Resonance: 0")

            # Personality Dimension Sliders
            with gr.Column():
                with gr.Row():
                    extraversion = gr.Slider(
                        minimum=-1, maximum=1, value=0, step=0.1,
                        label="Extraversion"
                    )
                    agreeableness = gr.Slider(
                        minimum=-1, maximum=1, value=0, step=0.1,
                        label="Agreeableness"
                    )
                with gr.Row():
                    conscientiousness = gr.Slider(
                        minimum=-1, maximum=1, value=0, step=0.1,
                        label="Conscientiousness"
                    )
                    openness = gr.Slider(
                        minimum=-1, maximum=1, value=0, step=0.1,
                        label="Openness"
                    )
                with gr.Row():
                    neuroticism = gr.Slider(
                        minimum=-1, maximum=1, value=0, step=0.1,
                        label="Neuroticism"
                    )
                    creativity = gr.Slider(
                        minimum=-1, maximum=1, value=0, step=0.1,
                        label="Creativity"
                    )
                with gr.Row():
                    empathy = gr.Slider(
                        minimum=-1, maximum=1, value=0, step=0.1,
                        label="Empathy"
                    )
                    assertiveness = gr.Slider(
                        minimum=-1, maximum=1, value=0, step=0.1,
                        label="Assertiveness"
                    )

            # Advanced Settings
            with gr.Accordion("Advanced Settings", open=False):
                with gr.Row():
                    adaptation_threshold = gr.Slider(
                        minimum=0, maximum=1, value=0.3, step=0.05,
                        label="Adaptation Threshold"
                    )
                    context_decay = gr.Slider(
                        minimum=0.5, maximum=1, value=0.95, step=0.01,
                        label="Context Decay Rate"
                    )
                with gr.Row():
                    emotional_memory_days = gr.Number(
                        value=7, label="Emotional Memory Span (days)"
                    )
                    personality_momentum = gr.Slider(
                        minimum=0, maximum=1, value=0.8, step=0.05,
                        label="Personality Shift Momentum"
                    )

            # Visualization Tabs
            with gr.Tabs():
                # Personality Timeline
                with gr.Tab("Personality Evolution"):
                    personality_plot = gr.Plot(label="Personality Dimensions Over Time")
            
                # Interaction Analysis
                with gr.Tab("Interaction Patterns"):
                    with gr.Row():
                        interaction_plot = gr.Plot(label="Interaction History")
                        emotion_dist_plot = gr.Plot(label="Emotional Distribution")
            
                # Context Analysis
                with gr.Tab("Context Analysis"):
                    with gr.Row():
                        context_plot = gr.Plot(label="Context Influence")
                        topic_coherence_plot = gr.Plot(label="Topic Coherence")

            def update_personality_view():
                metrics = get_personality_metrics()
                patterns = get_interaction_patterns()
            
                # Update status labels
                status = f"Profile: {metrics['dominant_trait']} | Depth: {patterns['depth_trend']:.2f}"
                score = f"Interaction Score: {metrics['interaction_score']:.2f}"
                resonance = f"Emotional Resonance: {patterns['emotional_connection']:.2f}"
            
                # Update dimension sliders
                sliders = [
                    metrics[dim.value] for dim in PersonalityDimension
                ]
            
                # Create personality evolution plot
                fig1 = go.Figure()
                for dim in PersonalityDimension:
                    fig1.add_trace(go.Scatter(
                        x=metrics['timestamps'],
                        y=metrics[dim.value + '_history'],
                        name=dim.value.title(),
                        mode='lines'
                    ))
            
                # Create interaction pattern plots
                fig2 = go.Figure()
                fig2.add_trace(go.Scatter(
                    x=patterns['timestamps'],
                    y=patterns['interaction_scores'],
                    name='Interaction Score',
                    mode='lines',
                    line=dict(color='fuchsia')
                ))
            
                # Create emotional distribution plot
                fig3 = go.Figure(data=[go.Pie(
                    labels=list(patterns['emotion_distribution'].keys()),
                    values=list(patterns['emotion_distribution'].values()),
                    hole=.3
                )])
            
                # Create context influence plot
                fig4 = go.Figure()
                fig4.add_trace(go.Heatmap(
                    z=patterns['context_influence'],
                    x=list(PersonalityDimension.__members__.keys()),
                    y=list(patterns['context_tags']),
                    colorscale='Viridis'
                ))
            
                # Create topic coherence plot
                fig5 = go.Figure()
                fig5.add_trace(go.Scatter(
                    x=patterns['timestamps'],
                    y=patterns['topic_coherence'],
                    name='Topic Coherence',
                    mode='lines',
                    line=dict(color='indigo')
                ))
            
                return (
                    status, score, resonance,
                    *sliders,
                    fig1, fig2, fig3, fig4, fig5
                )

            def apply_personality_changes(*values):
                weights = {
                    dim.value: value 
                    for dim, value in zip(PersonalityDimension, values)
                }
                update_personality_weights(weights)
                return f"Updated personality weights: {', '.join(f'{k}={v:.2f}' for k,v in weights.items())}"

            def update_advanced_settings(threshold, decay, memory_days, momentum):
                update_personality_config({
                    'adaptation_threshold': threshold,
                    'context_decay_rate': decay,
                    'emotional_memory_span': timedelta(days=memory_days),
                    'personality_shift_momentum': momentum
                })
                return f"Updated configuration settings"

            # Update personality metrics every 5 seconds
            demo.load(
                update_personality_view,
                every=5,
                outputs=[
                    personality_status,
                    interaction_score,
                    emotional_resonance,
                    extraversion,
                    agreeableness,
                    conscientiousness,
                    openness,
                    neuroticism,
                    creativity,
                    empathy,
                    assertiveness,
                    personality_plot,
                    interaction_plot,
                    emotion_dist_plot,
                    context_plot,
                    topic_coherence_plot
                ]
            )

            # Apply slider changes
            all_sliders = [
                extraversion, agreeableness, conscientiousness,
                openness, neuroticism, creativity, empathy, assertiveness
            ]
            for slider in all_sliders:
                slider.change(
                    fn=apply_personality_changes,
                    inputs=all_sliders,
                    outputs=gr.Textbox(label="Status")
                )

            # Apply advanced settings changes
            for setting in [adaptation_threshold, context_decay, 
                           emotional_memory_days, personality_momentum]:
                setting.change(
                    fn=update_advanced_settings,
                    inputs=[
                        adaptation_threshold,
                        context_decay,
                        emotional_memory_days,
                        personality_momentum
                    ],
                    outputs=gr.Textbox(label="Status")
                )

        #
        # DEBUG
        #

        with gr.Tab("🪵 Debug / Log", id="debug"):
            debug_log = gr.Textbox(utils.logging.debug_log, lines=10, label="General Debug", autoscroll=True)
            rag_log = gr.Textbox(utils.logging.rag_log, lines=10, label="RAG Debug", autoscroll=True)
            kelvin_log = gr.Textbox(utils.logging.kelvin_log, lines=1, label="Random Temperature Readout")

            def update_logs():
                return utils.logging.debug_log, utils.logging.rag_log, utils.logging.kelvin_log

            demo.load(update_logs, every=0.05, outputs=[debug_log, rag_log, kelvin_log])



        #
        # MEDIA PLAYER
        #
        with gr.Tab("🎬 Media Player", id="media"):

            gr.Markdown("### 🎵 Music Player / 🎬 Video Player")
            gr.Markdown("Play local media files or stream from URLs. Supports audio (mp3, wav, ogg, flac) and video (mp4, webm, mkv).")

            with gr.Tabs() as media_tabs:
                # Music Player Tab
                with gr.Tab("🎵 Music", id="music_player"):
                    with gr.Row():
                        with gr.Column(scale=3):
                            # Audio player
                            audio_player = gr.Audio(label="Now Playing", type="filepath", interactive=False)
                            
                            # Current track info
                            current_track = gr.Textbox(label="Current Track", interactive=False, lines=2)
                            
                            with gr.Row():
                                play_btn = gr.Button("▶ Play", variant="primary", scale=1)
                                pause_btn = gr.Button("⏸ Pause", scale=1)
                                stop_btn = gr.Button("⏹ Stop", scale=1)
                            
                            with gr.Row():
                                volume_slider = gr.Slider(minimum=0, maximum=1, value=0.5, label="Volume", scale=3)
                                seek_slider = gr.Slider(minimum=0, maximum=100, value=0, label="Position %", scale=3)
                            
                            # Queue display
                            queue_display = gr.Textbox(label="Queue", interactive=False, lines=8)
                            
                            # Load local file
                            with gr.Row():
                                audio_file = gr.File(label="Load Audio File", file_types=[".mp3", ".wav", ".ogg", ".flac", ".m4a"])
                                load_audio_btn = gr.Button("Load File", scale=1)
                            
                            # URL input for streaming
                            with gr.Row():
                                audio_url = gr.Textbox(label="Stream URL (YouTube, SoundCloud, direct link)", placeholder="https://youtube.com/watch?v=... or direct audio URL", scale=3)
                                load_url_btn = gr.Button("Load URL", scale=1)
                            
                            # Playlist management
                            with gr.Row():
                                playlist_file = gr.File(label="Load Playlist (.m3u, .pls, .txt)", file_types=[".m3u", ".pls", ".txt"])
                                load_playlist_btn = gr.Button("Load Playlist", scale=1)
                                clear_queue_btn = gr.Button("Clear Queue", scale=1)
                            next_track_btn = gr.Button("⏭ Next Track", scale=1)
                            prev_track_btn = gr.Button("⏮ Previous Track", scale=1)

                # Video Player Tab
                with gr.Tab("🎬 Video", id="video_player"):
                    with gr.Row():
                        with gr.Column(scale=3):
                            # Video player
                            video_player = gr.Video(label="Now Playing", interactive=False)
                            
                            # Current video info
                            current_video = gr.Textbox(label="Current Video", interactive=False, lines=2)
                            
                            with gr.Row():
                                v_play_btn = gr.Button("▶ Play", variant="primary", scale=1)
                                v_pause_btn = gr.Button("⏸ Pause", scale=1)
                                v_stop_btn = gr.Button("⏹ Stop", scale=1)
                            
                            with gr.Row():
                                v_volume_slider = gr.Slider(minimum=0, maximum=1, value=0.5, label="Volume", scale=3)
                                v_seek_slider = gr.Slider(minimum=0, maximum=100, value=0, label="Position %", scale=3)
                            
                            # Load local file
                            with gr.Row():
                                video_file = gr.File(label="Load Video File", file_types=[".mp4", ".webm", ".mkv", ".avi", ".mov"])
                                load_video_btn = gr.Button("Load File", scale=1)
                            
                            # URL input for streaming
                            with gr.Row():
                                video_url = gr.Textbox(label="Stream URL (YouTube, direct link)", placeholder="https://youtube.com/watch?v=... or direct video URL", scale=3)
                                load_video_url_btn = gr.Button("Load URL", scale=1)
                            
                            # Fullscreen toggle
                            fullscreen_btn = gr.Button("⛶ Toggle Fullscreen", scale=1)

                # Watch Together Tab - AI watches/listens with you and comments
                with gr.Tab("🤝 Watch Together", id="watch_together"):
                    gr.Markdown("### 🤝 Watch Together Mode")
                    gr.Markdown("The AI can **watch entire movies with you** (extracting & analyzing frames throughout), "
                                "**remember them**, and **commentary in real-time** or **recall later**.")

                    with gr.Tabs() as watch_sub_tabs:
                        # Live Commentary Tab
                        with gr.Tab("💬 Live Commentary", id="watch_live"):
                            with gr.Row():
                                with gr.Column(scale=2):
                                    # Watch Together Controls
                                    watch_together_enabled = gr.Checkbox(label="Enable Live Commentary", value=False)
                                    commentary_interval = gr.Slider(minimum=10, maximum=300, value=30, step=5, 
                                                                    label="Commentary Interval (seconds)")
                                    commentary_style = gr.Dropdown(
                                        choices=["Casual friend", "Movie critic", "Excited fan", "Analytical observer", 
                                                 "Mystery theater host", "Romantic comedy narrator"],
                                        value="Casual friend",
                                        label="Commentary Style"
                                    )
                                    auto_pause_on_comment = gr.Checkbox(label="Pause media during AI commentary", value=True)

                                    start_watch_btn = gr.Button("▶ Start Live Commentary", variant="primary", scale=1)
                                    stop_watch_btn = gr.Button("⏹ Stop Live Commentary", scale=1)

                                    # Current media info
                                    watch_media_info = gr.Textbox(label="Currently Watching", interactive=False, lines=2)
                                    watch_status = gr.Textbox(label="Status", interactive=False, lines=3)

                                with gr.Column(scale=3):
                                    # AI Commentary Log
                                    commentary_log = gr.Textbox(label="AI Commentary", interactive=False, lines=20, 
                                                                autoscroll=True)
                                    
                                    # Live commentary display
                                    live_commentary = gr.Textbox(label="Latest Commentary", interactive=False, lines=3)

                                    # Manual trigger
                                    with gr.Row():
                                        trigger_commentary_btn = gr.Button("💬 Trigger Commentary Now", variant="secondary", scale=1)
                                        clear_log_btn = gr.Button("Clear Log", scale=1)

                            # Watch Together settings
                            with gr.Accordion("Advanced Settings", open=False):
                                gr.Markdown("**Vision Analysis** (for video):")
                                with gr.Row():
                                    vision_detail = gr.Slider(minimum=1, maximum=5, value=3, step=1, 
                                                              label="Detail Level (1=brief, 5=comprehensive)")
                                    include_timestamps = gr.Checkbox(label="Include timestamps in commentary", value=True)
                                
                                gr.Markdown("**Audio Analysis** (for music):")
                                with gr.Row():
                                    audio_analysis_type = gr.Dropdown(
                                        choices=["Mood/Vibe", "Genre/Style", "Lyrics (if available)", "Technical (tempo, key, etc.)"],
                                        value="Mood/Vibe",
                                        label="Audio Analysis Focus"
                                    )
                                
                                gr.Markdown("**Commentary Filtering**:")
                                with gr.Row():
                                    min_commentary_length = gr.Slider(minimum=10, maximum=200, value=30, step=10,
                                                                      label="Minimum commentary length (chars)")
                                    filter_repetitive = gr.Checkbox(label="Filter repetitive commentary", value=True)

                        # Full Movie Processing Tab
                        with gr.Tab("🎬 Process Full Movie", id="watch_process"):
                            gr.Markdown("### 🎬 Process Entire Movie for Memory")
                            gr.Markdown("Upload a video file. The AI will extract frames throughout the movie, "
                                        "analyze each with the vision model, generate a summary, and store everything "
                                        "in long-term memory for later recall and commentary.")

                            with gr.Row():
                                with gr.Column(scale=2):
                                    # Video upload
                                    process_video_file = gr.File(
                                        label="Video File to Process", 
                                        file_types=[".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"],
                                        scale=3
                                    )
                                    
                                    with gr.Row():
                                        process_interval = gr.Slider(minimum=5, maximum=60, value=15, step=5,
                                                                     label="Frame Interval (seconds)", scale=2)
                                        process_max_frames = gr.Slider(minimum=10, maximum=200, value=50, step=5,
                                                                       label="Max Frames to Analyze", scale=2)
                                        process_detail = gr.Slider(minimum=1, maximum=5, value=3, step=1,
                                                                   label="Vision Detail Level", scale=2)

                                    process_video_btn = gr.Button("🎬 Process Movie", variant="primary", scale=1)
                                    process_cancel_btn = gr.Button("⏹ Cancel", scale=1)

                                    # Progress display
                                    process_progress = gr.Slider(minimum=0, maximum=1, value=0, 
                                                                 label="Progress", interactive=False)
                                    process_status = gr.Textbox(label="Status", interactive=False, lines=3)

                                with gr.Column(scale=3):
                                    # Results display
                                    process_results = gr.Textbox(label="Movie Analysis Results", interactive=False, lines=25)
                                    
                                    # Quick actions after processing
                                    with gr.Row():
                                        query_processed_btn = gr.Button("💬 Ask About This Movie", variant="secondary", scale=1)
                                        add_to_live_btn = gr.Button("➕ Add to Live Commentary Context", scale=1)

                        # Movie Memory / Recall Tab
                        with gr.Tab("🧠 Movie Memory", id="watch_memory"):
                            gr.Markdown("### 🧠 Movie Memory & Recall")
                            gr.Markdown("Ask the AI about movies it has watched/processed. It will recall from "
                                        "long-term memory and RAG database.")

                            with gr.Row():
                                with gr.Column(scale=2):
                                    # Movie selection
                                    watched_movies_list = gr.Textbox(label="Movies in Memory", interactive=False, lines=5)
                                    refresh_movies_btn = gr.Button("🔄 Refresh List", scale=1)
                                    
                                    selected_movie = gr.Dropdown(
                                        label="Select Movie", choices=[], allow_custom_value=True, scale=3
                                    )
                                    
                                    memory_query = gr.Textbox(
                                        label="Ask About Movie", 
                                        placeholder="What happened in the ending? Who was the villain? Describe the opening scene...",
                                        lines=3
                                    )
                                    
                                    with gr.Row():
                                        recall_btn = gr.Button("💭 Recall Memory", variant="primary", scale=1)
                                        describe_movie_btn = gr.Button("📝 Full Description", scale=1)
                                        compare_btn = gr.Button("⚖️ Compare Movies", scale=1)

                                with gr.Column(scale=3):
                                    # Memory response
                                    memory_response = gr.Textbox(label="AI Memory Response", interactive=False, lines=25)
                                    
                                    # Related movies
                                    related_movies = gr.Textbox(label="Related in Memory", interactive=False, lines=5)

                    # Shared settings accordion
                    with gr.Accordion("Shared Settings", open=False):
                        gr.Markdown("**Vision Analysis** (for video):")
                        with gr.Row():
                            vision_detail = gr.Slider(minimum=1, maximum=5, value=3, step=1, 
                                                      label="Detail Level (1=brief, 5=comprehensive)")
                            include_timestamps = gr.Checkbox(label="Include timestamps in commentary", value=True)
                        
                        gr.Markdown("**Audio Analysis** (for music):")
                        with gr.Row():
                            audio_analysis_type = gr.Dropdown(
                                choices=["Mood/Vibe", "Genre/Style", "Lyrics (if available)", "Technical (tempo, key, etc.)"],
                                value="Mood/Vibe",
                                label="Audio Analysis Focus"
                            )
                        
                        gr.Markdown("**Commentary Filtering**:")
                        with gr.Row():
                            min_commentary_length = gr.Slider(minimum=10, maximum=200, value=30, step=10,
                                                              label="Minimum commentary length (chars)")
                            filter_repetitive = gr.Checkbox(label="Filter repetitive commentary", value=True)

                # Discord Music Integration Tab
                with gr.Tab("🤖 Discord Music", id="discord_music"):
                    gr.Markdown("Control the Discord music bot from here. Requires Discord bot to be connected to a voice channel.")
                    
                    with gr.Row():
                        with gr.Column(scale=2):
                            discord_queue = gr.Textbox(label="Discord Queue", interactive=False, lines=10)
                            d_play_btn = gr.Button("▶ Play", variant="primary", scale=1)
                            d_pause_btn = gr.Button("⏸ Pause", scale=1)
                            d_stop_btn = gr.Button("⏹ Stop", scale=1)
                            d_skip_btn = gr.Button("⏭ Skip", scale=1)
                            d_volume = gr.Slider(minimum=0, maximum=1, value=0.5, label="Volume", scale=3)
                        
                        with gr.Column(scale=2):
                            d_url = gr.Textbox(label="Add to Queue (URL/Search)", placeholder="YouTube URL or search query", scale=3)
                            d_add_btn = gr.Button("Add to Queue", scale=1)
                            d_clear_btn = gr.Button("Clear Queue", scale=1)
                            d_shuffle_btn = gr.Button("🔀 Shuffle", scale=1)
                            d_loop_btn = gr.Button("🔁 Loop: Off", scale=1)
                            d_now_playing = gr.Textbox(label="Now Playing", interactive=False, lines=2)

            # Media status
            media_status = gr.Textbox(label="Status", interactive=False, lines=2)

            # Media player functions
            def load_audio_file(file):
                if file is None:
                    return None, "No file selected", "No file loaded"
                return file.name, f"Loaded: {os.path.basename(file.name)}", f"Ready to play: {os.path.basename(file.name)}"

            def load_video_file(file):
                if file is None:
                    return None, "No file selected", "No file loaded"
                return file.name, f"Loaded: {os.path.basename(file.name)}", f"Ready to play: {os.path.basename(file.name)}"

            def load_audio_url(url):
                if not url or not url.strip():
                    return None, "No URL provided", "No URL loaded"
                # For now, just pass the URL to the audio player
                # In a full implementation, this would use yt-dlp to extract audio
                return url.strip(), f"Streaming: {url.strip()}", f"Ready to stream: {url.strip()}"

            def load_video_url(url):
                if not url or not url.strip():
                    return None, "No URL provided", "No URL loaded"
                return url.strip(), f"Streaming: {url.strip()}", f"Ready to stream: {url.strip()}"

            # Connect music player events
            load_audio_btn.click(fn=load_audio_file, inputs=audio_file, outputs=[audio_player, current_track, media_status])
            load_video_btn.click(fn=load_video_file, inputs=video_file, outputs=[video_player, current_video, media_status])
            load_url_btn.click(fn=load_audio_url, inputs=audio_url, outputs=[audio_player, current_track, media_status])
            load_video_url_btn.click(fn=load_video_url, inputs=video_url, outputs=[video_player, current_video, media_status])

# Placeholder functions for controls
            def media_action(action, player_type="audio"):
                return f"{action.capitalize()} {player_type} - implement with actual player backend"

            play_btn.click(fn=lambda: media_action("play", "audio"), outputs=media_status)
            pause_btn.click(fn=lambda: media_action("pause", "audio"), outputs=media_status)
            stop_btn.click(fn=lambda: media_action("stop", "audio"), outputs=media_status)
            next_track_btn.click(fn=lambda: media_action("next", "audio"), outputs=media_status)
            prev_track_btn.click(fn=lambda: media_action("previous", "audio"), outputs=media_status)

            v_play_btn.click(fn=lambda: media_action("play", "video"), outputs=media_status)
            v_pause_btn.click(fn=lambda: media_action("pause", "video"), outputs=media_status)
            v_stop_btn.click(fn=lambda: media_action("stop", "video"), outputs=media_status)

            # Discord music integration
            def discord_music_status():
                try:
                    from utils.z_waif_discord import get_discord_bot
                    bot = get_discord_bot()
                    if bot and bot.music:
                        return "Discord music bot connected"
                    return "Discord bot not connected to voice"
                except Exception as e:
                    return f"Error: {e}"

            def discord_add_url(url):
                try:
                    from utils.z_waif_discord import get_discord_bot
                    bot = get_discord_bot()
                    if bot and bot.music and bot._music_channel:
                        return f"Queued: {url} (async)"
                    return "Discord music not ready"
                except Exception as e:
                    return f"Error: {e}"

            d_add_btn.click(fn=discord_add_url, inputs=d_url, outputs=d_now_playing)
            d_play_btn.click(fn=lambda: "Play - implement async", outputs=d_now_playing)
            d_pause_btn.click(fn=lambda: "Pause - implement async", outputs=d_now_playing)
            d_stop_btn.click(fn=lambda: "Stop - implement async", outputs=d_now_playing)
            d_skip_btn.click(fn=lambda: "Skip - implement async", outputs=d_now_playing)
            d_clear_btn.click(fn=lambda: "Clear - implement async", outputs=d_now_playing)

            demo.load(discord_music_status, every=10, outputs=discord_queue)

            #
            # Watch Together Functions (Enhanced with video_processor)
            #
            _watch_together_state = {"enabled": False, "thread": None, "last_commentary": "", "log": [], "current_movie": None}

            # Import video_processor
            try:
                from utils.video_processor import VideoProcessor, query_movie_memory, list_watched_movies
                _video_processor = VideoProcessor()
            except ImportError as e:
                logging.warning(f"video_processor not available: {e}")
                _video_processor = None

            def get_current_media():
                """Get info about currently playing media from music/video tabs."""
                media_info = []
                if current_track.value and "Loaded" in str(current_track.value):
                    media_info.append(f"Music: {current_track.value}")
                if audio_player.value:
                    media_info.append(f"Audio file: {os.path.basename(audio_player.value) if isinstance(audio_player.value, str) else 'stream'}")
                if current_video.value and "Loaded" in str(current_video.value):
                    media_info.append(f"Video: {current_video.value}")
                if video_player.value:
                    media_info.append(f"Video file: {os.path.basename(video_player.value) if isinstance(video_player.value, str) else 'stream'}")
                return "\n".join(media_info) if media_info else "No media loaded. Load something in Music or Video tab first."

            def generate_commentary(media_context, style="Casual friend", detail_level=3, 
                                  analysis_type="Mood/Vibe", min_length=30):
                """Generate AI commentary on the current media, using movie memory if available."""
                try:
                    import API.Oogabooga_Api_Support as ooga
                    
                    # Include movie memory if watching a processed movie
                    memory_context = ""
                    if _watch_together_state["current_movie"]:
                        memory_context = (f"\n\nMovie memory context for "
                                          f"'{_watch_together_state['current_movie']}':\n")
                        try:
                            from utils.video_processor import query_movie_memory
                            memory_context += query_movie_memory(_watch_together_state["current_movie"], "Full context for live commentary")
                        except Exception:
                            pass
                    
                    style_prompts = {
                        "Casual friend": "You're hanging out with a friend watching this. Comment naturally like you'd talk to a buddy.",
                        "Movie critic": "You're a professional film critic. Analyze cinematography, acting, direction, themes.",
                        "Excited fan": "You're super excited and expressive! React with enthusiasm and emotion!",
                        "Analytical observer": "You're an analytical observer. Note details, patterns, symbolism, technical aspects.",
                        "Mystery theater host": "You're hosting a mystery theater. Build suspense, note clues, be dramatic.",
                        "Romantic comedy narrator": "You're narrating a rom-com. Be witty, notice romantic tension, be playful."
                    }
                    
                    style_prompt = style_prompts.get(style, style_prompts["Casual friend"])
                    
                    prompt = f"""{style_prompt}

Currently watching: {media_context}{memory_context}

Generate a brief, engaging commentary (minimum {min_length} chars) about what's happening. 
Be specific to the content. Don't be generic - react to actual details.
Include your personality and the requested style."""

                    ooga.send_via_oogabooga(prompt)
                    commentary = ooga.receive_via_oogabooga()
                    
                    if len(commentary) < min_length:
                        return generate_commentary(media_context, style, detail_level, analysis_type, min_length)
                    
                    if filter_repetitive.value and _watch_together_state["last_commentary"]:
                        if commentary.lower().strip() == _watch_together_state["last_commentary"].lower().strip():
                            return generate_commentary(media_context, style, detail_level, analysis_type, min_length)
                    
                    _watch_together_state["last_commentary"] = commentary
                    return commentary
                except Exception as e:
                    return f"Commentary generation error: {e}"

            def trigger_commentary_now(enabled, style, detail_level, analysis_type, min_length, filter_rep):
                """Manually trigger a commentary."""
                if not enabled:
                    return "Live Commentary is not enabled", "", commentary_log.value
                
                media_info = get_current_media()
                if "No media loaded" in media_info:
                    return "No media loaded. Load something in Music or Video tab first.", "", commentary_log.value
                
                commentary = generate_commentary(media_info, style, detail_level, analysis_type, min_length)
                 
                timestamp = datetime.datetime.now().strftime("%H:%M:%S")
                log_entry = f"[{timestamp}] {commentary}"
                _watch_together_state["log"].append(log_entry)
                
                if len(_watch_together_state["log"]) > 50:
                    _watch_together_state["log"] = _watch_together_state["log"][-50:]
                
                log_text = "\n\n".join(_watch_together_state["log"])
                return f"Commentary generated at {timestamp}", commentary, log_text

            def start_watch_together(enabled, interval, style, auto_pause, detail_level, analysis_type, min_length, filter_rep):
                """Start the Live Commentary background thread."""
                if not enabled:
                    return "Live Commentary stopped", "Disabled", commentary_log.value
                
                media_info = get_current_media()
                if "No media loaded" in media_info:
                    return "Error: No media loaded", "Error", commentary_log.value
                
                _watch_together_state["enabled"] = True
                
                def watch_loop():
                    while _watch_together_state["enabled"]:
                        time.sleep(interval)
                        if not _watch_together_state["enabled"]:
                            break
                        
                        commentary = generate_commentary(
                            get_current_media(), style, detail_level, analysis_type, min_length
                        )
                        
                        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
                        log_entry = f"[{timestamp}] {commentary}"
                        _watch_together_state["log"].append(log_entry)
                        
                        if len(_watch_together_state["log"]) > 50:
                            _watch_together_state["log"] = _watch_together_state["log"][-50:]
                
                thread = threading.Thread(target=watch_loop, daemon=True)
                _watch_together_state["thread"] = thread
                thread.start()
                
                log_text = "\n\n".join(_watch_together_state["log"])
                return f"Live Commentary started (every {interval}s)", "Running", log_text

            def stop_watch_together():
                """Stop the Live Commentary background thread."""
                _watch_together_state["enabled"] = False
                if _watch_together_state["thread"]:
                    _watch_together_state["thread"].join(timeout=2)
                    _watch_together_state["thread"] = None
                
                log_text = "\n\n".join(_watch_together_state["log"])
                return "Live Commentary stopped", "Stopped", log_text

            def clear_commentary_log():
                """Clear the commentary log."""
                _watch_together_state["log"] = []
                _watch_together_state["last_commentary"] = ""
                return "Log cleared", "", ""

            # Full Movie Processing Functions
            def process_movie(file, interval, max_frames, detail_level):
                """Process a full movie for memory."""
                if file is None:
                    return 0, "No file selected", "No file selected"
                
                if _video_processor is None:
                    return 0, "Video processor not available", "Error: video_processor module not loaded"
                
                video_path = file.name if hasattr(file, 'name') else str(file)
                
                def progress_cb(progress, message):
                    # Update progress via gr.Info or similar
                    pass
                
                def complete_cb(analysis):
                    _watch_together_state["current_movie"] = analysis.video_name
                    result_text = f"""Movie Processing Complete!

**Movie:** {analysis.video_name}
**Duration:** {analysis.duration:.1f}s ({analysis.duration/60:.1f} min)
**FPS:** {analysis.fps:.1f}
**Frames Analyzed:** {len(analysis.analyzed_frames)}

**Summary:**
{analysis.summary}

**Key Scenes:**
"""
                    for f in analysis.analyzed_frames[:10]:
                        result_text += f"  [{f.timestamp:.1f}s] {f.description[:100]}\n"
                    
                    result_text += f"\nStored in memory for later recall."
                    return 1.0, "Complete", result_text
                
                # Start processing in background
                def run_processing():
                    _video_processor.process_video(
                        video_path=video_path,
                        interval_seconds=interval,
                        max_frames=max_frames,
                        detail_level=detail_level,
                        progress_callback=progress_cb,
                        complete_callback=complete_cb
                    )
                
                import threading
                thread = threading.Thread(target=run_processing, daemon=True)
                thread.start()
                
                return 0.05, "Processing started...", "Movie processing started in background. Check status for updates."
            
            def cancel_movie_processing():
                if _video_processor:
                    _video_processor.stop()
                return 0, "Cancelled", "Movie processing cancelled."
            
            def refresh_movie_list():
                if _video_processor is None:
                    return "Video processor not available", gr.update(choices=[])
                
                movies = list_watched_movies()
                if movies:
                    return f"Movies in memory:\n" + "\n".join(f"  • {m}" for m in movies), gr.update(choices=movies)
                return "No movies in memory yet. Process a movie first!", gr.update(choices=[])
            
            def recall_movie_memory(movie_name, query):
                if not movie_name:
                    return "Select a movie first."
                return query_movie_memory(movie_name, query)
            
            def describe_movie(movie_name):
                if not movie_name:
                    return "Select a movie first."
                return query_movie_memory(movie_name, "Give me a full description of this movie including plot, characters, themes, and memorable scenes.")
            
            def compare_movies(movie_name):
                if not movie_name:
                    return "Select a movie to compare."
                # Could implement comparison logic
                return f"Comparison feature coming soon. Selected: {movie_name}"
             
            def query_processed_movie(movie_name, query=""):
                if not movie_name:
                    _watch_together_state["current_movie"] = None
                    return "No movie selected."
                _watch_together_state["current_movie"] = movie_name
                return f"Now using '{movie_name}' as context for live commentary."
             
            def add_movie_to_live_context(movie_name):
                _watch_together_state["current_movie"] = movie_name
                return f"Added '{movie_name}' to live commentary context."

        # Connect Process Full Movie events
        process_video_btn.click(
            fn=process_movie,
            inputs=[process_video_file, process_interval, process_max_frames, process_detail],
            outputs=[process_progress, process_status, process_results]
        )
        
        process_cancel_btn.click(
            fn=cancel_movie_processing,
            outputs=[process_progress, process_status, process_results]
        )
        
        # Connect Movie Memory events
        refresh_movies_btn.click(
            fn=refresh_movie_list,
            outputs=[watched_movies_list, selected_movie]
        )
        
        recall_btn.click(
            fn=recall_movie_memory,
            inputs=[selected_movie, memory_query],
            outputs=memory_response
        )
        
        describe_movie_btn.click(
            fn=describe_movie,
            inputs=selected_movie,
            outputs=memory_response
        )
        
        compare_btn.click(
            fn=compare_movies,
            inputs=selected_movie,
            outputs=memory_response
        )
        
        # Quick action buttons
        query_processed_btn.click(
            fn=query_processed_movie,
            inputs=selected_movie,
            outputs=process_results
        )
        
        add_to_live_btn.click(
            fn=add_movie_to_live_context,
            inputs=selected_movie,
            outputs=process_results
        )
        
        # Auto-refresh movie list on tab load
        demo.load(refresh_movie_list, outputs=[watched_movies_list, selected_movie])

        #
        # LINKS
        #

        def trigger_commentary_now(enabled, style, detail_level, analysis_type, min_length, filter_rep):
                """Manually trigger a commentary."""
                if not enabled:
                    return "Watch Together is not enabled", "", commentary_log.value
                
                media_info = get_current_media()
                if "No media loaded" in media_info:
                    return "No media loaded. Load something in Music or Video tab first.", "", commentary_log.value
                
                commentary = generate_commentary(media_info, style, detail_level, analysis_type, min_length)
                
                # Add to log
                timestamp = datetime.datetime.now().strftime("%H:%M:%S")
                log_entry = f"[{timestamp}] {commentary}"
                _watch_together_state["log"].append(log_entry)
                
                # Keep log manageable
                if len(_watch_together_state["log"]) > 50:
                    _watch_together_state["log"] = _watch_together_state["log"][-50:]
                
                log_text = "\n\n".join(_watch_together_state["log"])
                return f"Commentary generated at {timestamp}", commentary, log_text
 
        def start_watch_together(enabled, interval, style, auto_pause, detail_level, analysis_type, min_length, filter_rep):
            """Start the Watch Together background thread."""
            if not enabled:
                return "Watch Together stopped", "Disabled", commentary_log.value
            
            media_info = get_current_media()
            if "No media loaded" in media_info:
                return "Error: No media loaded", "Error", commentary_log.value
                
                _watch_together_state["enabled"] = True
                
                def watch_loop():
                    while _watch_together_state["enabled"]:
                        time.sleep(interval)
                        if not _watch_together_state["enabled"]:
                            break
                        
                        # Generate commentary
                        commentary = generate_commentary(
                            get_current_media(), style, detail_level, analysis_type, min_length
                        )
                        
                        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
                        log_entry = f"[{timestamp}] {commentary}"
                        _watch_together_state["log"].append(log_entry)
                        
                        if len(_watch_together_state["log"]) > 50:
                            _watch_together_state["log"] = _watch_together_state["log"][-50:]
                
                import threading
                thread = threading.Thread(target=watch_loop, daemon=True)
                _watch_together_state["thread"] = thread
                thread.start()
                
                log_text = "\n\n".join(_watch_together_state["log"])
                return f"Watch Together started (every {interval}s)", "Running", log_text

            def stop_watch_together():
                """Stop the Watch Together background thread."""
                _watch_together_state["enabled"] = False
                if _watch_together_state["thread"]:
                    _watch_together_state["thread"].join(timeout=2)
                    _watch_together_state["thread"] = None
                
                log_text = "\n\n".join(_watch_together_state["log"])
                return "Watch Together stopped", "Stopped", log_text

            def clear_commentary_log():
                """Clear the commentary log."""
                _watch_together_state["log"] = []
                _watch_together_state["last_commentary"] = ""
                return "Log cleared", "", ""

            # Connect Watch Together events
            start_watch_btn.click(
                fn=start_watch_together,
                inputs=[watch_together_enabled, commentary_interval, commentary_style, 
                        auto_pause_on_comment, vision_detail, audio_analysis_type,
                        min_commentary_length, filter_repetitive],
                outputs=[watch_status, live_commentary, commentary_log]
            )
            
            stop_watch_btn.click(
                fn=stop_watch_together,
                outputs=[watch_status, live_commentary, commentary_log]
            )
            
            trigger_commentary_btn.click(
                fn=trigger_commentary_now,
                inputs=[watch_together_enabled, commentary_style, vision_detail,
                        audio_analysis_type, min_commentary_length, filter_repetitive],
                outputs=[watch_status, live_commentary, commentary_log]
            )
            
            clear_log_btn.click(
                fn=clear_commentary_log,
                outputs=[watch_status, live_commentary, commentary_log]
            )
            
            # Update media info periodically
            def update_watch_media_info():
                return get_current_media()
            
            demo.load(update_watch_media_info, every=5, outputs=watch_media_info)

        #
        # LINKS
        #

        with gr.Tab("🔗 Links", id="links"):

            links_text = (
                          "Github Project:\n" +
                          "https://github.com/SugarcaneDefender/z-waif \n" +
                          "\n" +
                          "Documentation:\n" +
                          "https://docs.google.com/document/d/1qzY09kcwfbZTaoJoQZDAWv282z88jeUCadivLnKDXCo/edit?usp=sharing \n" +
                          "\n" +
                          "YouTube:\n" +
                          "https://www.youtube.com/@SugarcaneDefender \n" +
                          "\n" +
                          "Support more development on Ko-Fi:\n" +
                          "https://ko-fi.com/zwaif \n" +
                          "\n" +
                          "Email me for premium AI-waifu development, install, and assistance:\n" +
                          "zwaif77@gmail.com")

            rag_log = gr.Textbox(links_text, lines=14, label="Links")









    # Apply the saved theme live on page load.
    demo.load(fn=lambda: get_customization().active_theme_css(), js=_APPLY_THEME_JS)

    def navigate_ui(command):
        intent = parse_command(command or "")
        if intent is None:
            return gr.Tabs(), "Didn't catch that. Try one of: " + ", ".join(available_tabs())
        return gr.Tabs(selected=intent.tab), "Opened: {0}".format(intent.title)

    def navigate_voice(audio_path):
        if not audio_path:
            return gr.Tabs(), "No audio recorded."
        try:
            from utils.transcriber_translate import to_transcribe_original_language

            text = to_transcribe_original_language(audio_path)
        except Exception as e:
            return gr.Tabs(), "Speech recognition unavailable ({0}). Type the command instead.".format(e)
        return navigate_ui(text)

    nav_button.click(fn=navigate_ui, inputs=nav_input, outputs=[main_tabs, nav_status])
    nav_input.submit(fn=navigate_ui, inputs=nav_input, outputs=[main_tabs, nav_status])
    if nav_audio is not None:
        nav_audio.stop_recording(fn=navigate_voice, inputs=nav_audio, outputs=[main_tabs, nav_status])


def launch_demo():
    demo.launch(server_port=7864)


