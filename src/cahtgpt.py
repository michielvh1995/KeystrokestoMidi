import mido
from mido import Message, MidiFile, MidiTrack

# Define MIDI constants
NOTE_ON = 'note_on'  # Drum note-on message (channel 10)
NOTE_OFF = 'note_off'  # Drum note-off message (channel 10)
DEFAULT_VELOCITY = 100
DEFAULT_CHANNEL = 9  # Channel 10 (zero-based indexing)

# Function to generate an EDM-style beat at a given tempo (in BPM)
def generate_edm_beat(tempo, length=8):
    track = MidiTrack()
    track.append(Message('program_change', program=118, time=0))  # Choose General MIDI Percussion bank
    
    ticks_per_beat = mido.bpm2tempo(tempo) // 500  # Tempo in microseconds per beat
    ticks_per_note = ticks_per_beat // 4  # Assuming quarter notes
    
    # Define drum pattern (kick, snare, closed hi-hat, open hi-hat)
    drum_pattern = [
        [36],  # Kick drum (bass)
        [38],  # Snare drum
        [42],  # Closed hi-hat
        [46]   # Open hi-hat
    ]
    
    # Adjust the drum pattern based on tempo
    if tempo > 120:
        drum_pattern.extend([
            [38, 42],  # Snare and closed hi-hat together
            [36, 46]   # Kick and open hi-hat together
        ])
    
    # Generate the EDM beat pattern
    for i in range(length):
        for notes in drum_pattern[i % len(drum_pattern)]:
            # Note on
            track.append(Message(NOTE_ON, note=notes, velocity=DEFAULT_VELOCITY, time=0))
            # Note off after a short duration
            track.append(Message(NOTE_OFF, note=notes, velocity=DEFAULT_VELOCITY, time=ticks_per_note // 2))
        
        # Pause before next beat
        track.append(Message('note_off', note=0, velocity=0, time=ticks_per_note // 2))
    
    return track


# Function to generate an EDM-style beat with increasing tempo
def generate_edm_beat_with_increasing_tempo(start_tempo=60, end_tempo=180, length=100):
    track = MidiTrack()
    
    for i in range(length):
        current_tempo = start_tempo + (i / length) * (end_tempo - start_tempo)
        track += generate_edm_beat(current_tempo)
    
    return track

# Function to save MIDI file
def save_midi(file_path, tracks):
    mid = MidiFile()
    for track in tracks:
        mid.tracks.append(track)
    mid.save(file_path)

if __name__ == "__main__":
    # Generate an EDM-style beat with increasing tempo
    edm_beat_with_increasing_tempo = generate_edm_beat_with_increasing_tempo()
    
    # Save the track to a MIDI file
    save_midi("edm_beat_with_increasing_tempo.mid", [edm_beat_with_increasing_tempo])