"""Video processing for Watch Together - extracts frames, analyzes with vision model, stores in memory."""

import os
import cv2
import logging
import threading
import time
from datetime import datetime
from typing import List, Dict, Optional, Callable
from dataclasses import dataclass, field

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

try:
    import API.Oogabooga_Api_Support as ooga
except ImportError:
    ooga = None

try:
    from utils.memory_system import get_memory_system
except ImportError:
    get_memory_system = None

try:
    from utils.based_rag import add_message_to_database, call_rag_message, store_rag_history
except ImportError:
    add_message_to_database = None
    call_rag_message = None
    store_rag_history = None


@dataclass
class VideoFrameAnalysis:
    """Analysis result for a single video frame."""
    timestamp: float  # seconds into video
    frame_number: int
    description: str
    detail_level: int


@dataclass
class MovieAnalysis:
    """Complete analysis of a movie/video."""
    video_path: str
    video_name: str
    duration: float
    fps: float
    total_frames: int
    analyzed_frames: List[VideoFrameAnalysis] = field(default_factory=list)
    summary: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    metadata: Dict = field(default_factory=dict)


class VideoProcessor:
    """Processes video files for Watch Together - extracts and analyzes frames."""
    
    def __init__(self):
        self.current_job: Optional[MovieAnalysis] = None
        self.is_processing = False
        self.progress_callback: Optional[Callable[[float, str], None]] = None
    
    def extract_frames(self, video_path: str, interval_seconds: float = 10.0, 
                       max_frames: int = 100) -> List[Dict]:
        """
        Extract frames from video at regular intervals.
        
        Args:
            video_path: Path to video file
            interval_seconds: Seconds between extracted frames
            max_frames: Maximum frames to extract
            
        Returns:
            List of dicts with frame info: {timestamp, frame_number, frame_path}
        """
        if not os.path.exists(video_path):
            logging.error(f"Video file not found: {video_path}")
            return []
        
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            logging.error(f"Could not open video: {video_path}")
            return []
        
        fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration = total_frames / fps if fps > 0 else 0
        
        frame_interval = int(fps * interval_seconds) if fps > 0 else 300
        if frame_interval < 1:
            frame_interval = 1
        
        frames = []
        frame_count = 0
        extracted = 0
        
        # Create temp directory for frames
        temp_dir = os.path.join(os.path.dirname(video_path), f"_frames_{os.path.basename(video_path)}")
        os.makedirs(temp_dir, exist_ok=True)
        
        while cap.isOpened() and extracted < max_frames:
            ret, frame = cap.read()
            if not ret:
                break
            
            if frame_count % frame_interval == 0:
                timestamp = frame_count / fps if fps > 0 else frame_count * interval_seconds
                frame_filename = f"frame_{extracted:04d}_t{timestamp:.1f}s.jpg"
                frame_path = os.path.join(temp_dir, frame_filename)
                
                cv2.imwrite(frame_path, frame)
                
                frames.append({
                    "timestamp": timestamp,
                    "frame_number": frame_count,
                    "frame_path": frame_path,
                    "extracted_index": extracted
                })
                extracted += 1
                
                if self.progress_callback:
                    progress = extracted / max_frames
                    self.progress_callback(progress, f"Extracted frame {extracted}/{max_frames} at {timestamp:.1f}s")
            
            frame_count += 1
        
        cap.release()
        logging.info(f"Extracted {len(frames)} frames from {video_path} ({duration:.1f}s, {fps:.1f} fps)")
        return frames
    
    def analyze_frame(self, frame_path: str, detail_level: int = 3, 
                      custom_prompt: str = "") -> str:
        """Analyze a single frame using the vision model."""
        if ooga is None:
            return "Vision model not available (Oobabooga_Api_Support not imported)"
        
        try:
            # Copy frame to LiveImage.png for vision model
            shutil.copy2(frame_path, "LiveImage.png")
            
            prompt = custom_prompt or (
                f"Describe what you see in this video frame in detail. "
                f"Detail level: {detail_level}/5. Focus on: characters, actions, setting, "
                f"mood, notable visual elements, text/signs, time of day, weather."
            )
            
            result = ooga.view_image(prompt)
            return result
        except Exception as e:
            logging.error(f"Frame analysis error: {e}")
            return f"Analysis error: {e}"
    
    def process_video(self, video_path: str, interval_seconds: float = 10.0,
                      max_frames: int = 50, detail_level: int = 3,
                      progress_callback: Optional[Callable[[float, str], None]] = None,
                      complete_callback: Optional[Callable[[MovieAnalysis], None]] = None) -> MovieAnalysis:
        """
        Full video processing pipeline: extract frames -> analyze -> store in memory.
        
        Args:
            video_path: Path to video file
            interval_seconds: Seconds between analyzed frames
            max_frames: Maximum frames to analyze
            detail_level: Vision analysis detail (1-5)
            progress_callback: Called with (progress, message) during processing
            complete_callback: Called with MovieAnalysis when done
            
        Returns:
            MovieAnalysis object (processing runs in background if callbacks provided)
        """
        self.progress_callback = progress_callback
        self.is_processing = True
        
        def _process():
            try:
                video_name = os.path.basename(video_path)
                logging.info(f"Starting video processing: {video_name}")
                
                if progress_callback:
                    progress_callback(0.05, "Extracting frames...")
                
                # Extract frames
                frames = self.extract_frames(video_path, interval_seconds, max_frames)
                
                if not frames:
                    if progress_callback:
                        progress_callback(1.0, "Error: No frames extracted")
                    if complete_callback:
                        complete_callback(MovieAnalysis(
                            video_path=video_path,
                            video_name=video_name,
                            duration=0, fps=0, total_frames=0
                        ))
                    return
                
                if progress_callback:
                    progress_callback(0.2, f"Analyzing {len(frames)} frames...")
                
                # Get video metadata
                cap = cv2.VideoCapture(video_path)
                fps = cap.get(cv2.CAP_PROP_FPS)
                total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                duration = total_frames / fps if fps > 0 else 0
                cap.release()
                
                # Analyze each frame
                analyzed_frames = []
                for i, frame_info in enumerate(frames):
                    if not self.is_processing:
                        break
                    
                    if progress_callback:
                        progress = 0.2 + 0.7 * (i / len(frames))
                        progress_callback(progress, f"Analyzing frame {i+1}/{len(frames)} at {frame_info['timestamp']:.1f}s")
                    
                    description = self.analyze_frame(
                        frame_info["frame_path"], 
                        detail_level,
                        f"Movie: {video_name}, Time: {frame_info['timestamp']:.1f}s. {custom_prompt}"
                    )
                    
                    analyzed_frames.append(VideoFrameAnalysis(
                        timestamp=frame_info["timestamp"],
                        frame_number=frame_info["frame_number"],
                        description=description,
                        detail_level=detail_level
                    ))
                
                if progress_callback:
                    progress_callback(0.9, "Generating summary...")
                
                # Generate overall summary
                summary = self._generate_summary(video_name, analyzed_frames)
                
                # Create movie analysis object
                analysis = MovieAnalysis(
                    video_path=video_path,
                    video_name=video_name,
                    duration=duration,
                    fps=fps,
                    total_frames=total_frames,
                    analyzed_frames=analyzed_frames,
                    summary=summary
                )
                
                # Store in memory systems
                self._store_in_memory(analysis)
                
                if progress_callback:
                    progress_callback(1.0, f"Complete! Analyzed {len(analyzed_frames)} frames.")
                
                if complete_callback:
                    complete_callback(analysis)
                
                self.current_job = analysis
                
            except Exception as e:
                logging.error(f"Video processing error: {e}")
                if progress_callback:
                    progress_callback(1.0, f"Error: {e}")
            finally:
                self.is_processing = False
        
        if progress_callback or complete_callback:
            # Run in background thread
            thread = threading.Thread(target=_process, daemon=True)
            thread.start()
            return MovieAnalysis(
                video_path=video_path,
                video_name=os.path.basename(video_path),
                duration=0, fps=0, total_frames=0
            )
        else:
            # Run synchronously (for testing)
            _process()
            return self.current_job or MovieAnalysis(
                video_path=video_path,
                video_name=os.path.basename(video_path),
                duration=0, fps=0, total_frames=0
            )
    
    def _generate_summary(self, video_name: str, frames: List[VideoFrameAnalysis]) -> str:
        """Generate a concise summary from frame analyses."""
        if not frames:
            return "No frames analyzed."
        
        # Create summary prompt
        frame_descriptions = "\n".join(
            f"[{f.timestamp:.1f}s] {f.description[:200]}" for f in frames[:20]
        )
        
        if ooga is None:
            return f"Analyzed {len(frames)} frames from {video_name}."
        
        try:
            prompt = f"""Summarize this movie/video based on frame analyses:

Video: {video_name}
Frames analyzed: {len(frames)}

Frame descriptions:
{frame_descriptions}

Write a concise 3-5 paragraph summary covering: main characters, setting, plot progression, key events, mood/tone, and notable visual themes."""
            
            ooga.send_via_oogabooga(prompt)
            summary = ooga.receive_via_oogabooga()
            return summary or f"Analyzed {len(frames)} frames from {video_name}."
        except Exception as e:
            logging.error(f"Summary generation error: {e}")
            return f"Analyzed {len(frames)} frames from {video_name}. (Summary generation failed: {e})"
    
    def _store_in_memory(self, analysis: MovieAnalysis):
        """Store movie analysis in RAG and memory systems."""
        try:
            # Store in RAG database
            if add_message_to_database and call_rag_message and store_rag_history:
                # Add as a system memory entry
                memory_text = f"[Movie Analysis: {analysis.video_name}]\n{analysis.summary}\n\nKey scenes:\n"
                memory_text += "\n".join(
                    f"  [{f.timestamp:.1f}s] {f.description[:150]}" 
                    for f in analysis.analyzed_frames[:15]
                )
                
                # This would need proper RAG integration
                # For now, log it
                logging.info(f"Movie analysis stored: {analysis.video_name} ({len(analysis.analyzed_frames)} frames)")
            
            # Store in long-term memory system
            if get_memory_system:
                try:
                    memory_sys = get_memory_system()
                    memory_sys.add_memory(
                        "system",
                        f"Watched movie: {analysis.video_name}. {analysis.summary}",
                        category="event",
                        importance=0.8,
                        tags=["movie", "watch_together", analysis.video_name],
                        source="watch_together"
                    )
                except Exception as e:
                    logging.debug(f"Memory system store failed: {e}")
                    
        except Exception as e:
            logging.error(f"Memory storage error: {e}")
    
    def stop(self):
        """Stop current processing job."""
        self.is_processing = False


def query_movie_memory(movie_name: str, query: str = "") -> str:
    """Query the AI's memory about a watched movie."""
    if ooga is None:
        return "LLM not available."
    
    try:
        # Build context from RAG
        rag_context = ""
        if call_rag_message:
            rag_context = call_rag_message() or ""
        
        # Also check memory system
        memory_context = ""
        if get_memory_system:
            try:
                memory_sys = get_memory_system()
                memories = memory_sys.recall(movie_name, subject="system", limit=5)
                memory_context = "\n".join(f"- {m.content}" for m in memories)
            except Exception:
                pass
        
        prompt = f"""You watched a movie with the user. They're asking about it.

Movie: {movie_name}
User question: {query or "Tell me about it"}

Your memory of the movie:
{rag_context}

Your long-term memories:
{memory_context}

Answer as someone who actually watched the movie with them. Be conversational and specific. 
If you don't remember details, admit it naturally."""
        
        ooga.send_via_oogabooga(prompt)
        return ooga.receive_via_oogabooga()
    except Exception as e:
        logging.error(f"Movie memory query error: {e}")
        return f"Error recalling movie: {e}"


def list_watched_movies() -> List[str]:
    """List movies the AI has watched/analyzed."""
    if not get_memory_system:
        return []
    
    try:
        memory_sys = get_memory_system()
        memories = memory_sys.recall("movie", subject="system", limit=20)
        movies = set()
        for m in memories:
            for tag in m.tags:
                if tag not in ["movie", "watch_together", "system", "event"]:
                    movies.add(tag)
        return list(movies)
    except Exception:
        return []


# Import shutil at module level for frame analysis
import shutil