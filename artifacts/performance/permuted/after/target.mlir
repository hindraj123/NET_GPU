module {
  %0 = tinygpu.global_id
  %1 = tinygpu.const 48
  %2 = tinygpu.add %0, %1
  %3 = tinygpu.load %0
  %4 = tinygpu.const 8
  %5 = tinygpu.add %0, %4
  %6 = tinygpu.load %5
  %7 = tinygpu.load %3
  tinygpu.store %2, %7
  %8 = tinygpu.const 16
  %9 = tinygpu.add %6, %8
  %10 = tinygpu.load %9
  %11 = tinygpu.const 8
  %12 = tinygpu.add %2, %11
  tinygpu.store %12, %10
  %13 = tinygpu.const 16
  %14 = tinygpu.add %3, %13
  %15 = tinygpu.load %14
  %16 = tinygpu.const 16
  %17 = tinygpu.add %2, %16
  tinygpu.store %17, %15
  %18 = tinygpu.load %6
  %19 = tinygpu.const 24
  %20 = tinygpu.add %2, %19
  tinygpu.store %20, %18
  tinygpu.ret
}

