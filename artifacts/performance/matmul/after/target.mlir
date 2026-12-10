module {
  %0 = tinygpu.global_id
  %1 = tinygpu.const 4
  %2 = tinygpu.divu %0, %1
  %3 = tinygpu.const 4
  %4 = tinygpu.mul %2, %3
  %5 = tinygpu.sub %0, %4
  %6 = tinygpu.const 16
  %7 = tinygpu.add %5, %6
  %8 = tinygpu.load %4
  %9 = tinygpu.load %7
  %10 = tinygpu.mul %8, %9
  %11 = tinygpu.const 1
  %12 = tinygpu.add %4, %11
  %13 = tinygpu.const 20
  %14 = tinygpu.add %5, %13
  %15 = tinygpu.load %12
  %16 = tinygpu.load %14
  %17 = tinygpu.mul %15, %16
  %18 = tinygpu.add %10, %17
  %19 = tinygpu.const 2
  %20 = tinygpu.add %4, %19
  %21 = tinygpu.const 24
  %22 = tinygpu.add %5, %21
  %23 = tinygpu.load %20
  %24 = tinygpu.load %22
  %25 = tinygpu.mul %23, %24
  %26 = tinygpu.add %18, %25
  %27 = tinygpu.const 3
  %28 = tinygpu.add %4, %27
  %29 = tinygpu.const 28
  %30 = tinygpu.add %5, %29
  %31 = tinygpu.load %28
  %32 = tinygpu.load %30
  %33 = tinygpu.mul %31, %32
  %34 = tinygpu.add %26, %33
  %35 = tinygpu.const 32
  %36 = tinygpu.add %0, %35
  tinygpu.store %36, %34
  tinygpu.ret
}

