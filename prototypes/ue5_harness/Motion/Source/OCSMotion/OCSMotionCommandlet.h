/*
SPDX-License-Identifier: MIT OR Apache-2.0 — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
*/

#pragma once

#include "Commandlets/Commandlet.h"
#include "OCSMotionCommandlet.generated.h"

UCLASS()
class UOCSMotionCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    UOCSMotionCommandlet();
    virtual int32 Main(const FString& Params) override;
};
