import random
import logging
from datetime import timedelta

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
        "# Z-Waif\n"
        "Use the **Navigate** bar below (voice or text) to jump between tabs.\n\n"
        "**Groups:** 💬 Assistant (Chat, VTuber, Ensemble, Visual) · "
        "📊 Insights (Analytics, Emotion, Performance, Memory) · "
        "🏠 Automation (Smart Home, Weather & Calendar) · "
        "🎛️ Tools (Studio, Customize, Batch, Diagnostics, Plugins) · "
        "⚙️ System (Settings, Character, Behaviours, Personality, Debug, Links, AI)"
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


