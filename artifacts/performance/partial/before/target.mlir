module {
  %0 = tinygpu.global_id
  %1 = tinygpu.const 2
  %2 = tinygpu.mul %0, %1
  %3 = tinygpu.const 4
  %4 = tinygpu.mul %0, %3
  %5 = tinygpu.const 30
  %6 = tinygpu.add %4, %5
  %7 = tinygpu.load %2
  %8 = tinygpu.const 1
  %9 = tinygpu.add %2, %8
  %10 = tinygpu.load %9
  %11 = tinygpu.load %7
  tinygpu.store %6, %11
  %12 = tinygpu.const 1
  %13 = tinygpu.add %10, %12
  %14 = tinygpu.load %13
  %15 = tinygpu.const 1
  %16 = tinygpu.add %6, %15
  tinygpu.store %16, %14
  %17 = tinygpu.const 1
  %18 = tinygpu.add %7, %17
  %19 = tinygpu.load %18
  %20 = tinygpu.const 2
  %21 = tinygpu.add %6, %20
  tinygpu.store %21, %19
  %22 = tinygpu.load %10
  %23 = tinygpu.const 3
  %24 = tinygpu.add %6, %23
  tinygpu.store %24, %22
  tinygpu.ret
}

