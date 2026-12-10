module {
  %0 = tinygpu.global_id
  %1 = tinygpu.const 16
  %2 = tinygpu.const 32
  %3 = tinygpu.add %0, %1
  %4 = tinygpu.add %0, %2
  %5 = tinygpu.load %0
  %6 = tinygpu.load %3
  %7 = tinygpu.add %5, %6
  tinygpu.store %4, %7
  tinygpu.ret
}

