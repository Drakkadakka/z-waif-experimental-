import pyaudio
import wave
import os
import audioop
from pydub import AudioSegment
from typing import Optional, Callable

CHUNK = 1024
FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE = 44100

current_directory = os.path.dirname(os.path.abspath(__file__))
FILENAME = "voice.wav"
SAVE_PATH = os.path.join(current_directory, "resource", "voice_in", FILENAME)

def get_speak_input() -> bool:
    """Get speak input state without direct import"""
    from utils.hotkeys import get_speak_input
    return get_speak_input()

def record():
    p = pyaudio.PyAudio()
    stream = p.open(format=FORMAT, channels=CHANNELS, rate=RATE, input=True, frames_per_buffer=CHUNK)
    frames = []

    while get_speak_input():
        data = stream.read(CHUNK)
        frames.append(data)

    stream.stop_stream()
    stream.close()
    p.terminate()

    wf = wave.open(SAVE_PATH, 'wb')
    wf.setnchannels(CHANNELS)
    wf.setsampwidth(p.get_sample_size(FORMAT))
    wf.setframerate(RATE)
    wf.writeframes(b''.join(frames))
    wf.close()

    return SAVE_PATH


# Plays an MP3 file from disk
def play_mp3(path: str, audio_level_callback: Optional[Callable[[float], None]] = None) -> None:
    audio_file = AudioSegment.from_file(path, format="mp3")
    play_mp3_memory(audio_file, audio_level_callback)


# Plays an MP3 file already loaded in memory (pydub AudioSegment)
def play_mp3_memory(audio_file: AudioSegment, audio_level_callback: Optional[Callable[[float], None]] = None) -> None:
    p = pyaudio.PyAudio()
    stream = p.open(
        format=pyaudio.paInt16,
        channels=audio_file.channels,
        rate=audio_file.frame_rate,
        output=True,
    )

    chunk_size = 1024
    data = audio_file.raw_data
    while data:
        chunk = data[:chunk_size]
        stream.write(chunk)
        data = data[chunk_size:]
        if audio_level_callback is not None:
            volume = audioop.rms(chunk, 2)
            normalized_volume = (volume / 32767) * 100
            audio_level_callback(normalized_volume / 14)

    stream.stop_stream()
    stream.close()
    p.terminate()


# Plays a WAV file already opened with wave
def play_wav_memory(audio_file: wave.Wave_read, audio_level_callback: Optional[Callable[[float], None]] = None) -> None:
    p = pyaudio.PyAudio()
    stream = p.open(
        format=p.get_format_from_width(audio_file.getsampwidth()),
        channels=audio_file.getnchannels(),
        rate=audio_file.getframerate(),
        output=True,
    )

    chunk_size = 1024
    data = audio_file.readframes(chunk_size)
    while data:
        stream.write(data)
        data = audio_file.readframes(chunk_size)
        if audio_level_callback is not None and data:
            volume = audioop.rms(data, 2)
            audio_level_callback(volume / 10000)

    stream.stop_stream()
    stream.close()
    p.terminate()


# Plays a WAV file from disk
def play_wav(path: str, audio_level_callback: Optional[Callable[[float], None]] = None) -> None:
    audio_file = wave.open(path)
    play_wav_memory(audio_file, audio_level_callback)