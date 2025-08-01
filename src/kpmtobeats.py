import time
import rtmidi

from threading import Thread
from pynput import keyboard

from rtmidi.midiutil import open_midioutput
from rtmidi.midiconstants import (ALL_SOUND_OFF, BANK_SELECT_LSB,
                                  BANK_SELECT_MSB, CHANNEL_VOLUME,
                                  CONTROL_CHANGE, NOTE_ON, PROGRAM_CHANGE)

# We need to:
#  1) capture keys
#  2) Count the amount of strokes per second
#  3) Average this over time to get a smoothed KPM cruve

MINBPM = 30
MAXBPM = 160
MINNOTECOUNT = 1/4

FUNKYDRUMMER = """
    #  1...|...|...|...
    36 x.x.......x..x.. Bassdrum
    38 ....x..m.m.mx..m Snare
    42 xxxxx.x.xxxxx.xx Closed Hi-hat
    46 .....x.x.....x.. Open Hi-hat
"""

class KPMTracker:
    loop: bool = True

    key_count: int = 0

    past_counts: list[int] = []
    total_count: int = 0

    max_seconds: int = 60

    kpm: int = 0

    def __init__(self):
        self.listener = keyboard.Listener(
            on_press=self.on_press,
            on_release=self.on_release)
        self.listener.start()
        

    def on_press(self, key):
        self.key_count += 1
    
    def on_release(self, key):
        """ Function to be executed when a key is released. 
        This can for example be used to end the script whenever the esc button is released.

        When this function returns False the listener is stopped
        """
        if key == keyboard.Key.f1:
            self.loop = False
            return False
        
        return True
        
        if key == keyboard.Key.esc:
            # Stop listener
            self.loop = False
            return False
    
    def Run(self, time_step : float = 0) -> None:
        """ This function is the "game loop" of the keystroke listener.
        This one executes everything that happens per second:
        - Update the keycount list (add current count, remove oldest)
        - Calculate the smoothed KPM
        """

        i : int = 0         # DEBUG: for exporting the data to a .csv file for plotting

        while self.loop:
            i += 1         # DEBUG: for exporting the data to a .csv file for plotting

            self.past_counts.append(self.key_count)

            # Add the new counts and remove the oldest one
            self.total_count += self.key_count
            if len(self.past_counts) > self.max_seconds:
                self.total_count -= self.past_counts.pop(0)

            # Calculate the actual keys per minute
            self.kpm = self.total_count / self.max_seconds * 60


            print(f'Pressed {self.key_count} keys in the past second. KPM is now {self.kpm}')


            self.key_count = 0      # Reset the current second count

            # Then sleep the thread for 1 second
            time.sleep(1)


class MIDIPattern:
    def __init__(self, notes: str, tone: int):
        self.tone = tone
        self.notes = notes

        self.count = 0

    def Playstep(self, midiout, channel = 0):
        if self.count == len(self.notes):
            self.count = 0
        
        midiout.send_message([NOTE_ON | channel, self.tone, self.notes[self.count]])
        self.count += 1

class MIDIDrums(MIDIPattern):
    velocities = {
        "-": None,  # continue note
        ".": 0,     # off
        "+": 10,    # ghost
        "s": 60,    # soft
        "m": 100,   # medium
        "x": 120,   # hard
    }

    def __init__(self, notes: str, tone: int):
        super().__init__(notes, tone)
        self.volumes = []
        self._from_pattern(notes)
    
    def _from_pattern(self, notes: str):
        """ Turn the input pattern into the notes and volumes
        """
        for symbol in notes:
            self.volumes.append(self.velocities.get(symbol))

    def Playstep(self, midiout, channel = 0):
        if self.count == len(self.volumes):
            self.count = 0
        
        midiout.send_message([NOTE_ON | channel, self.tone, self.volumes[self.count]])
        self.count += 1


class Instrument:
    def __init__(self, channel, patterns : list[MIDIPattern]):
        self.channel = channel
        self.patterns = patterns

    def Playstep(self, midiout):
        for pattern in self.patterns:
            pattern.Playstep(midiout, self.channel)



class MIDIStreamer:
    def __init__(self, kpmtracker : KPMTracker, patterns : list[Instrument]):
        self.midiout = rtmidi.MidiOut()
        available_ports = self.midiout.get_ports()

        if available_ports:
            self.midiout.open_port(0)
        else:
            self.midiout.open_virtual_port("My virtual output")
        
        cc = CONTROL_CHANGE | 0
        self.midiout.send_message([PROGRAM_CHANGE, CHANNEL_VOLUME, 127 & 0x7F])

        self.patterns = patterns
        

        self.kpm_tracker = kpmtracker
        self.kpm_thread = Thread(target=self.kpm_tracker.Run)

        time.sleep(0.1)

    def run(self):

        started = time.time()
        nexttime = started

        self.kpm_thread.start()

        time.sleep(0.3)


        # Generates 240*MINNOTECOUNT beats of music. Basically 240 / KPM * MINNOTECOUNT
        for i in range(240):
            if self.kpm_tracker.loop is False:
                break # Do this so we can cancel the script by pressing the right key
            
            # Get the dynamic KPM from the KPMTracker
            kpm = max(MINBPM, min(self.kpm_tracker.kpm, MAXBPM))
            interval = 60 / kpm * MINNOTECOUNT

            # Basically is dit de stap die zegt welke notes ik moet spelen.
            # Ik wil dit generaten aan de hand van de vorige muziek (i.e. progressie) en aan de BPM.
            # Dus aggressievere muziek bij snellere BPM... of ik gebruik de spotify API ofzo?
            for pattern in self.patterns:
                pattern.Playstep(self.midiout)

            nexttime += interval
            timetowait = max(0, nexttime - time.time())

            if timetowait > 2:      # DEBUG
                print(f'nexttime: = started + i*interval = {nexttime} = {started} + {i}*{interval}, now is {time.time()}')
            if timetowait > 0:
                print(f'  Step {i}, Sleeps {timetowait}')
                time.sleep(timetowait)

        # Killing and cleaning the other threads
        self.kpm_tracker.loop = False
        self.kpm_thread.join()

        del self.kpm_thread
        del self.midiout





if __name__ == '__main__':
# Collect events until released
    kpmT = KPMTracker()

    bassdrum = MIDIDrums("x...x...x...x...", 36)
    snaredrum = MIDIDrums("....x..m.m.mx..m", 38)
    hi_hat = MIDIDrums("xxxxx.x.xxxxx.xx", 42)

    drum = Instrument(9, [bassdrum, snaredrum, hi_hat])
    piano = Instrument(0, [MIDIPattern([36, 36, 60,], 60)])

    midistream = MIDIStreamer(kpmT, [drum, piano])

    midistream.run()


    print("done")






def comments():
    # if __name__ == '__main__':
    #     # ...or, in a non-blocking fashion:
    #     listener = keyboard.Listener(
    #         on_press=KPMListener.on_press,
    #         on_release=KPMListener.on_release)
    #     listener.start()
        
    # def on_press(key):
    #     try:
    #         print('alphanumeric key {0} pressed'.format(
    #             key.char))
    #     except AttributeError:
    #         print('special key {0} pressed'.format(
    #             key))

    # def on_release(key):
    #     print('{0} released'.format(
    #         key))
    #     if key == keyboard.Key.esc:
    #         # Stop listener
    #         return False
    pass
