# MicroPython capture script for the Tiny Tapeout demo board (DB v3, RP2350B).
#
# Takes over the project clock pin with a PIO state machine that produces
# clk = fs and samples uio[7:0] (N half) and uo_out[7:0] (P half), 16 contiguous
# GPIOs 25..40, once per clock period (half a period after
# the rising edge, when the flip-flop outputs are settled). Samples are moved
# into RAM with DMA, no gaps, then written to flash as raw bytes.
#
#   mpremote run capture_vco_adc.py        (or copy to the board and import)
#   mpremote cp :vco_adc.bin .             then: python3 decode_vco_adc.py vco_adc.bin
#
# NOT TESTED ON HARDWARE. Pin numbers follow ttboard/pins/gpio_map_dbv3.py
# (RP_PROJCLK = 16, UIO0..7 = 25..32, UO_OUT0..7 = 33..40). Check them against your
# SDK version. GPIOs above 31 need the RP2350B PIO GPIO window (base 16); recent
# MicroPython sets it from the pins given to StateMachine.

import array
import machine
import rp2
import time
from ttboard.demoboard import DemoBoard

SYS_HZ = 120_000_000
CYCLES = 6               # PIO cycles per sample: fs = SYS_HZ / CYCLES = 20 MHz
NSAMP = 65536            # samples to capture (2 per 32-bit word, 16 bits each)
CLK_PIN = 16
UIO0_PIN = 25

tt = DemoBoard.get()
tt.shuttle.tt_um_arcadia1_vco_adc.enable()
tt.clock_project_stop()          # release the clock pin from the SDK PWM
for p in range(UIO0_PIN, UIO0_PIN + 8):   # the chip drives uio, the RP2350 must only read
    machine.Pin(p, machine.Pin.IN)
machine.freq(SYS_HZ)

# Select raw-phase bypass mode (ui_in[0] = MODE_RAW = 1) while in reset so the on-chip
# CIC clocks stay gated off and uo_out/uio_out carry the 14 sampled VCO phases + monitors.
tt.ui_in = 1
# Pulse rst_n low to close the integrator reset switches (vg = vctrl) and pull ph6 high
# (XMvrst anti-latchup), then allow the bias and second-order loop to settle.
tt.reset_project(True)
time.sleep_us(10)
tt.reset_project(False)
time.sleep_us(50)


@rp2.asm_pio(sideset_init=rp2.PIO.OUT_LOW, in_shiftdir=rp2.PIO.SHIFT_LEFT,
             autopush=True, push_thresh=32, fifo_join=rp2.PIO.JOIN_RX)
def vco_cap():
    wrap_target()
    nop()            .side(1) [2]     # clk high for 3 cycles (25 ns @ 120 MHz)
    in_(pins, 16)    .side(0) [2]     # sample uio + uo_out, clk low for 3 cycles (25 ns)
    wrap()


sm = rp2.StateMachine(0, vco_cap, freq=SYS_HZ,
                      sideset_base=machine.Pin(CLK_PIN),
                      in_base=machine.Pin(UIO0_PIN))
buf = array.array('I', bytes(2 * NSAMP))  # 2*NSAMP bytes = NSAMP/2 words
dma = rp2.DMA()
ctrl = dma.pack_ctrl(size=2, inc_read=False, inc_write=True, treq_sel=4)  # DREQ_PIO0_RX0
dma.config(read=sm, write=buf, count=len(buf), ctrl=ctrl, trigger=True)
sm.active(1)
while dma.active():
    pass
sm.active(0)
dma.close()

with open('vco_adc.bin', 'wb') as f:
    f.write(buf)
print('captured', NSAMP, 'samples at', SYS_HZ // CYCLES, 'Hz into vco_adc.bin')
