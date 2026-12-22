#!/bin/sh
# Hyperframes extracts several sources concurrently. The host CPU count
# otherwise multiplies the decoder, scaler and encoder pools for every clip.
exec /usr/bin/ffmpeg -cpucount 1 -filter_threads 1 -filter_complex_threads 1 "$@"
