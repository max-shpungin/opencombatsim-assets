/*
SPDX-License-Identifier: MIT OR Apache-2.0 — Copyright (c) 2026 Max Shpungin & OpenCombatSim Contributors (https://github.com/max-shpungin/opencombatsim-assets).
*/
#pragma once

#include "Commandlets/Commandlet.h"
#include "InputCoreTypes.h"
#include "OCSSwitchCommandlet.generated.h"

class UPrimitiveComponent;

UCLASS()
class UOCSSwitchCommandlet : public UCommandlet
{
    GENERATED_BODY()

public:
    UOCSSwitchCommandlet();
    virtual int32 Main(const FString& Params) override;

private:
    UFUNCTION()
    void HandleClick(UPrimitiveComponent* Component, FKey Button);

    TFunction<void(UPrimitiveComponent*)> Submit;
};
